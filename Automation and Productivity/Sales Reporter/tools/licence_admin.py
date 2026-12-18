"""Seller's tool: set up licensing once, then make a licence key for each customer who pays.

Run from the Sales Reporter folder:

    python tools/licence_admin.py init
    python tools/licence_admin.py make --customer "Oludhe Retail" --months 1
    python tools/licence_admin.py make --customer "Oludhe Retail" --until 2027-12-31

`init` creates your private signing key in a folder outside the repo (default:
~/SalesReporterLicensing) and writes the matching public key to app/licence_public_key.pem,
which ships with the app. Keep the private key secret and backed up: anyone with it can make
keys, and without it you can't make keys that existing installs accept.

Every key you make is also added to keys_issued.csv next to the private key.
"""
import argparse
import calendar
import csv
import sys
from datetime import date, datetime
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

APP_FOLDER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP_FOLDER))

from app.licence import PUBLIC_KEY_PATH, make_key  # noqa: E402

DEFAULT_FOLDER = Path.home() / "SalesReporterLicensing"
PRIVATE_KEY_NAME = "licence_private_key.pem"
LOG_NAME = "keys_issued.csv"


def add_months(start, months):
    month_index = start.month - 1 + months
    year, month = start.year + month_index // 12, month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def init(folder, public_key_path=PUBLIC_KEY_PATH):
    folder = Path(folder)
    private_path = folder / PRIVATE_KEY_NAME
    if private_path.exists():
        raise SystemExit(f"{private_path} already exists. Not replacing it: keys made with it would stop working.")
    folder.mkdir(parents=True, exist_ok=True)
    private_key = Ed25519PrivateKey.generate()
    private_path.write_bytes(private_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ))
    Path(public_key_path).write_bytes(private_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ))
    return private_path


def load_private_key(folder):
    path = Path(folder) / PRIVATE_KEY_NAME
    if not path.exists():
        raise SystemExit(f"No private key at {path}. Run `python tools/licence_admin.py init` first.")
    return serialization.load_pem_private_key(path.read_bytes(), password=None)


def make(folder, customer, expires, today=None):
    key = make_key(load_private_key(folder), customer, expires)
    log_path = Path(folder) / LOG_NAME
    new_file = not log_path.exists()
    with open(log_path, "a", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        if new_file:
            writer.writerow(["issued", "customer", "expires", "key"])
        writer.writerow([(today or date.today()).isoformat(), customer, expires.isoformat(), key])
    return key


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--folder", default=DEFAULT_FOLDER, help=f"Where the private key lives (default {DEFAULT_FOLDER})")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Create your signing keys (once)")
    make_parser = commands.add_parser("make", help="Make a licence key for a customer")
    make_parser.add_argument("--customer", required=True, help="Business name, shown in the app")
    length = make_parser.add_mutually_exclusive_group(required=True)
    length.add_argument("--months", type=int, help="Key works for this many months from today")
    length.add_argument("--until", help="Last day the key works, as YYYY-MM-DD")
    args = parser.parse_args(argv)

    if args.command == "init":
        private_path = init(args.folder)
        print(f"Private key saved to {private_path}. Keep it secret and back it up.")
        print(f"Public key written to {PUBLIC_KEY_PATH}. Commit it so it ships with the app.")
        return

    expires = add_months(date.today(), args.months) if args.months else datetime.strptime(args.until, "%Y-%m-%d").date()
    key = make(args.folder, args.customer, expires)
    print(f"Licence key for {args.customer}, valid until {expires:%d %B %Y}:\n")
    print(key)


if __name__ == "__main__":
    main()
