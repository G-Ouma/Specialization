from datetime import date

import keyring
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from PySide6.QtWidgets import QApplication

from app import licence, report_job
from app.config import load_config, save_config
from app.credentials import SERVICE_NAME
from app.licence import DEVELOPER, EXPIRED, LICENSED, TRIAL, LicenceError, activate, licence_status, make_key, read_key

TODAY = date(2026, 12, 18)


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def keys(tmp_path, monkeypatch):
    """A fresh signing key pair, with the app pointed at its public half."""
    private_key = Ed25519PrivateKey.generate()
    public_path = tmp_path / "licence_public_key.pem"
    public_path.write_bytes(private_key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    monkeypatch.setattr(licence, "PUBLIC_KEY_PATH", public_path)
    return private_key


def test_a_signed_key_reads_back(keys):
    key = make_key(keys, "Oludhe Retail", date(2027, 1, 18))

    info = read_key(key, keys.public_key())

    assert key.startswith("SR1-")
    assert info.customer == "Oludhe Retail"
    assert info.expires == date(2027, 1, 18)


def test_spaces_and_line_breaks_in_a_pasted_key_are_ignored(keys):
    key = make_key(keys, "Shop", date(2027, 1, 18))
    assert read_key(f"  {key[:20]}\n{key[20:]} ", keys.public_key()).customer == "Shop"


def test_a_key_from_another_signer_is_rejected(keys):
    forged = make_key(Ed25519PrivateKey.generate(), "Shop", date(2099, 1, 1))
    with pytest.raises(LicenceError, match="isn't valid"):
        read_key(forged, keys.public_key())


def test_an_edited_key_is_rejected(keys):
    key = make_key(keys, "Shop", date(2027, 1, 1))
    payload, signature = key[4:].split(".")
    other = make_key(keys, "Shop", date(2099, 1, 1))[4:].split(".")[0]
    with pytest.raises(LicenceError):
        read_key(f"SR1-{other}.{signature}", keys.public_key())


@pytest.mark.parametrize("text", ["", "hello", "SR1-", "SR1-abc", "XX1-abc.def", "SR1-!!!.???"])
def test_rubbish_is_rejected_politely(keys, text):
    with pytest.raises(LicenceError):
        read_key(text, keys.public_key())


def test_without_a_public_key_licensing_is_off(tmp_path, monkeypatch):
    monkeypatch.setattr(licence, "PUBLIC_KEY_PATH", tmp_path / "missing.pem")
    status = licence_status(today=TODAY)
    assert status.state == DEVELOPER and status.can_send


def test_a_new_install_starts_a_14_day_trial(keys, fake_keyring):
    status = licence_status(today=TODAY)

    assert status.state == TRIAL and status.days_left == 14 and status.can_send
    assert load_config()["trial_started"] == "2026-12-18"
    assert fake_keyring[(SERVICE_NAME, licence.TRIAL_KEYRING_USER)] == "2026-12-18"
    assert status.describe() == "Free trial: 14 days left."


def test_the_trial_counts_down_and_ends(keys):
    licence_status(today=TODAY)
    assert licence_status(today=date(2026, 12, 31)).days_left == 1
    status = licence_status(today=date(2027, 1, 1))
    assert status.state == EXPIRED and not status.can_send
    assert "free trial has ended" in status.describe()


def test_deleting_the_settings_file_does_not_restart_the_trial(keys):
    licence_status(today=TODAY)
    config = load_config()
    config.pop("trial_started")
    save_config(config)

    assert licence_status(today=date(2027, 1, 5)).state == EXPIRED


def test_activating_a_key_licenses_the_app(keys):
    licence_status(today=TODAY)
    key = make_key(keys, "Oludhe Retail", date(2027, 6, 30))

    status = activate(key, today=date(2027, 2, 1))

    assert status.state == LICENSED and status.customer == "Oludhe Retail"
    assert load_config()["licence_key"] == key
    assert licence_status(today=date(2027, 6, 30)).state == LICENSED
    assert "Licensed to Oludhe Retail until 30 June 2027" in status.describe()


def test_an_ended_licence_stops_sending(keys):
    activate(make_key(keys, "Shop", date(2027, 1, 31)), today=TODAY)
    status = licence_status(today=date(2027, 2, 1))
    assert status.state == EXPIRED
    assert "ended on 31 January 2027" in status.describe()


def test_an_already_ended_key_is_not_accepted(keys):
    with pytest.raises(LicenceError, match="ended on"):
        activate(make_key(keys, "Shop", date(2026, 12, 1)), today=TODAY)


def test_licence_status_never_overwrites_settings_with_a_partial_config(keys):
    config = load_config()
    config["business_name"] = "Kept"
    save_config(config)

    licence_status({"licence_key": ""}, today=TODAY)

    assert load_config()["business_name"] == "Kept"


def test_sending_is_blocked_after_the_trial(keys, monkeypatch):
    config = load_config()
    config["trial_started"] = "2026-01-01"
    save_config(config)
    monkeypatch.setattr(report_job, "validate_config", lambda config: [])
    monkeypatch.setattr(report_job, "send_email", lambda *a, **k: pytest.fail("should not send"))

    with pytest.raises(ValueError, match="free trial has ended.*Licence page"):
        report_job.send_report_now(load_config())


def test_licence_page_activates_a_key(app, keys):
    from app.pages.licence_page import LicencePage

    page = LicencePage()
    assert page.status_label.text().startswith("Free trial:")
    changed = []
    page.licence_changed.connect(lambda: changed.append(True))

    page.key_input.setPlainText("not a key")
    page.activate_key()
    assert "doesn't look like" in page.message.text() and not changed

    page.key_input.setPlainText(make_key(keys, "Oludhe Retail", date(2099, 1, 1)))
    page.activate_key()
    assert changed == [True]
    assert page.status_label.text().startswith("Licensed to Oludhe Retail")
    assert page.key_input.toPlainText() == ""


def test_sidebar_shows_trial_days_and_opens_the_licence_page(app, keys):
    from app.gui import PAGE_NAMES, SalesReporterWindow

    window = SalesReporterWindow(tray_available=False)
    assert window.licence_label.text().startswith("Trial: ")
    window.licence_label.click()
    assert window.navigation.currentRow() == PAGE_NAMES.index("Licence")


def test_seller_tool_makes_keys_the_app_accepts(tmp_path, monkeypatch):
    import sys
    sys.path.insert(0, str(licence.PUBLIC_KEY_PATH.parent.parent / "tools"))
    import licence_admin

    public_path = tmp_path / "public.pem"
    monkeypatch.setattr(licence, "PUBLIC_KEY_PATH", public_path)
    folder = tmp_path / "seller"
    licence_admin.init(folder, public_path)
    with pytest.raises(SystemExit):
        licence_admin.init(folder, public_path)  # never replaces the signing key

    key = licence_admin.make(folder, "Shop", date(2027, 3, 31), today=TODAY)

    assert activate(key, today=TODAY).state == LICENSED
    assert "Shop,2027-03-31" in (folder / "keys_issued.csv").read_text()
    assert licence_admin.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
