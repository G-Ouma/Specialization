"""Free trial and licence keys.

A licence key is a small signed note: who it's for and the last day it works. It is signed with
a private key that only the seller keeps (see tools/licence_admin.py), and the app checks the
signature with the matching public key in app/licence_public_key.pem, so keys can't be forged
and nothing needs to go online.

New installs get TRIAL_DAYS free. After that, reports can't be sent until a valid key is entered;
the dashboard still works so nobody is locked out of their own figures.

A build without app/licence_public_key.pem (a developer's copy) has licensing switched off.
"""
import base64
import json
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import keyring
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.serialization import load_pem_public_key

from app.config import load_config, save_config
from app.credentials import SERVICE_NAME

logger = logging.getLogger(__name__)

TRIAL_DAYS = 14
KEY_PREFIX = "SR1"
PUBLIC_KEY_PATH = Path(__file__).resolve().parent / "licence_public_key.pem"
# A second copy of the trial start, so deleting config.json doesn't restart the trial.
TRIAL_KEYRING_USER = "trial-started"

LICENSED = "licensed"
TRIAL = "trial"
EXPIRED = "expired"
DEVELOPER = "developer"


class LicenceError(ValueError):
    """A key that can't be used, with a reason a shop owner can act on."""


@dataclass
class LicenceInfo:
    customer: str
    expires: date


@dataclass
class LicenceStatus:
    state: str
    days_left: int = 0
    customer: str = ""
    expires: date = None

    @property
    def can_send(self):
        return self.state in (LICENSED, TRIAL, DEVELOPER)

    def describe(self):
        if self.state == DEVELOPER:
            return "Developer build: licensing is off."
        if self.state == LICENSED:
            return f"Licensed to {self.customer} until {self.expires:%d %B %Y}."
        if self.state == TRIAL:
            days = "1 day" if self.days_left == 1 else f"{self.days_left} days"
            return f"Free trial: {days} left."
        if self.expires is not None:
            return f"Your licence ended on {self.expires:%d %B %Y}. Enter a new key to keep sending reports."
        return "Your free trial has ended. Enter a licence key to keep sending reports."

    def short_text(self):
        """For the sidebar."""
        if self.state == TRIAL:
            return f"Trial: {self.days_left} day{'s' if self.days_left != 1 else ''} left"
        if self.state == EXPIRED:
            return "Licence needed"
        return ""


def _b64encode(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64decode(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def load_public_key(path=None):
    path = Path(path or PUBLIC_KEY_PATH)
    if not path.exists():
        return None
    return load_pem_public_key(path.read_bytes())


def make_key(private_key, customer, expires):
    """Sign a key for `customer` that works until `expires` (a date). Used by tools/licence_admin.py."""
    payload = json.dumps({"c": customer.strip(), "e": expires.isoformat()}, separators=(",", ":")).encode("utf-8")
    signature = private_key.sign(payload)
    return f"{KEY_PREFIX}-{_b64encode(payload)}.{_b64encode(signature)}"


def read_key(key, public_key):
    """Check a key's signature and return who it's for and when it ends. Raises LicenceError."""
    key = "".join((key or "").split())  # pasted keys often pick up spaces or line breaks
    prefix, _, body = key.partition("-")
    payload_text, _, signature_text = body.partition(".")
    if prefix != KEY_PREFIX or not payload_text or not signature_text:
        raise LicenceError("That doesn't look like a Sales Reporter licence key. Copy the whole key, starting with SR1-.")
    try:
        payload = _b64decode(payload_text)
        public_key.verify(_b64decode(signature_text), payload)
        data = json.loads(payload)
        return LicenceInfo(customer=str(data["c"]), expires=date.fromisoformat(data["e"]))
    except InvalidSignature:
        raise LicenceError("That licence key isn't valid. Check it was copied exactly.") from None
    except (ValueError, KeyError, TypeError):
        raise LicenceError("That licence key is damaged. Copy it again from your email.") from None


def trial_start(config, today):
    """The day the trial began: the earliest of config.json and the credential store, else today."""
    found = []
    saved = config.get("trial_started", "")
    try:
        stored = keyring.get_password(SERVICE_NAME, TRIAL_KEYRING_USER) or ""
    except Exception:
        stored = ""
    for text in (saved, stored):
        try:
            found.append(date.fromisoformat(text))
        except ValueError:
            pass
    return min(found) if found else today


def remember_trial_start(start):
    # Read the file fresh: the config passed to licence_status may be a partial copy.
    config = load_config()
    if config.get("trial_started") != start.isoformat():
        config["trial_started"] = start.isoformat()
        save_config(config)
    try:
        if keyring.get_password(SERVICE_NAME, TRIAL_KEYRING_USER) != start.isoformat():
            keyring.set_password(SERVICE_NAME, TRIAL_KEYRING_USER, start.isoformat())
    except Exception:
        logger.warning("Could not save the trial start date to the credential store")


def licence_status(config=None, today=None, public_key=None):
    """Work out whether this copy can send reports: licensed, in its trial, expired, or a developer build."""
    config = config if config is not None else load_config()
    today = today or date.today()
    public_key = public_key if public_key is not None else load_public_key()
    if public_key is None:
        return LicenceStatus(DEVELOPER)

    ended = None
    if config.get("licence_key"):
        try:
            info = read_key(config["licence_key"], public_key)
        except LicenceError:
            info = None
        if info is not None and info.expires >= today:
            return LicenceStatus(LICENSED, (info.expires - today).days + 1, info.customer, info.expires)
        if info is not None:
            ended = info.expires

    start = trial_start(config, today)
    remember_trial_start(start)
    trial_end = start + timedelta(days=TRIAL_DAYS)
    if ended is None and today < trial_end:
        return LicenceStatus(TRIAL, (trial_end - today).days)
    return LicenceStatus(EXPIRED, expires=ended)


def activate(key, today=None, public_key=None):
    """Check and save a key. Returns the new LicenceStatus. Raises LicenceError if it can't be used."""
    today = today or date.today()
    public_key = public_key if public_key is not None else load_public_key()
    if public_key is None:
        raise LicenceError("This copy of the app has licensing switched off, so no key is needed.")
    info = read_key(key, public_key)
    if info.expires < today:
        raise LicenceError(f"That key ended on {info.expires:%d %B %Y}. Ask for a new one.")
    config = load_config()
    config["licence_key"] = "".join(key.split())
    save_config(config)
    logger.info("Licence activated until %s", info.expires.isoformat())
    return licence_status(config, today, public_key)


def check_can_send(config=None):
    """Raise ValueError with a clear message if the trial or licence has ended."""
    status = licence_status(config)
    if not status.can_send:
        raise ValueError(f"{status.describe()} Open the Licence page.")
    return status
