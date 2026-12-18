import os
import re
import json
import shutil
from datetime import datetime
from pathlib import Path

from platformdirs import user_data_dir

from app.reporting import PERIODS

APP_NAME = "SalesReporter"

# The app's own folder: code and the bundled sample data live here.
BASE_DIR = Path(__file__).resolve().parent.parent


def get_data_dir():
    """Where settings and history are kept for the signed-in user.

    Windows: C:\\Users\\<you>\\AppData\\Local\\SalesReporter. Set SALES_REPORTER_DATA_DIR to use
    another folder, for example a USB drive.
    """
    override = os.getenv("SALES_REPORTER_DATA_DIR")
    return Path(override) if override else Path(user_data_dir(APP_NAME, appauthor=False))


DATA_DIR = get_data_dir()
CONFIG_PATH = DATA_DIR / "config.json"

# Before this change, settings were stored in the app folder. They are copied across once.
LEGACY_CONFIG_PATH = BASE_DIR / "config.json"


def copy_legacy_file(legacy_path, new_path):
    """Copy a file from the old location if the new one doesn't exist yet. The old file is left in place."""
    if new_path.exists() or not legacy_path.exists():
        return False
    new_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(legacy_path, new_path)
    return True

DEFAULT_CONFIG = {
    "business_name": "My Business",
    "sales_file": "data/sales.csv",
    "currency": "KES",
    "sender_email": "",
    "sender_name": "",
    "recipient_email": "",
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "smtp_username": "",
    "smtp_security": "STARTTLS",
    "theme": "Light",
    "sidebar_collapsed": False,
    "date_column": "",
    "report_period": "All data",
    "schedule_enabled": False,
    "schedule_time": "08:00",
    "schedule_period": "Yesterday",
    "schedule_last_sent": "",
    "daily_contents": "report",
    "daily_combine": True,
    "column_mapping": {
        "transaction_id": "transaction_id",
        "item_name": "item_name",
        "quantity_sold": "quantity_sold",
        "price": "price",
        "stock_on_hand": "stock_on_hand",
        "restock_level": "restock_level"
    }
}


EMAIL_PATTERN = r"^[\w.+-]+@[\w-]+\.[\w.-]+$"


def is_valid_email(email):
    return isinstance(email, str) and re.match(EMAIL_PATTERN, email.strip()) is not None


def parse_recipients(value):
    """Split a comma- or semicolon-separated list of addresses into a clean list."""
    return [email.strip() for email in re.split(r"[,;]", value or "") if email.strip()]


SENDER_NAME_MAX = 60


def default_sender_name(config):
    return f"{str(config.get('business_name') or 'My Business').strip()} Reports"


def sender_display_name(config):
    """The name recipients see next to the sender address. Blank means "<business name> Reports"."""
    name = " ".join(str(config.get("sender_name") or "").split())  # no line breaks or doubled spaces in a header
    return name[:SENDER_NAME_MAX] or default_sender_name(config)


def resolve_sales_file_path(file_path):
    path = Path(file_path)
    return path if path.is_absolute() else BASE_DIR / path


def needs_setup(config):
    """True for a fresh install: setup was never finished and nothing has been filled in yet.

    People who set the app up before the wizard existed are not sent through it.
    """
    if config.get("setup_complete"):
        return False
    untouched = config.get("business_name") == DEFAULT_CONFIG["business_name"] and not config.get("sender_email")
    return untouched


def load_config():
    copy_legacy_file(LEGACY_CONFIG_PATH, CONFIG_PATH)
    if not CONFIG_PATH.exists():
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as file:
            saved_config = json.load(file)
    except json.JSONDecodeError as error:
        raise ValueError("Configuration file contains invalid JSON.") from error

    if not isinstance(saved_config, dict):
        raise ValueError("Configuration file must contain a JSON object.")

    column_mapping = saved_config.get("column_mapping", {})

    if not isinstance(column_mapping, dict):
        raise ValueError("Column mapping must be a JSON object.")

    config = {**DEFAULT_CONFIG, **saved_config}
    config["column_mapping"] = {**DEFAULT_CONFIG["column_mapping"], **column_mapping}

    return config


def set_aside_broken_config():
    """If config.json can't be read, rename it so the app can start with default settings.

    Returns the new path of the broken file, or None if the settings were fine.
    """
    try:
        load_config()
        return None
    except ValueError:
        backup = CONFIG_PATH.with_name(f"config.broken-{datetime.now():%Y%m%d-%H%M%S}.json")
        CONFIG_PATH.replace(backup)
        return backup


def save_config(config):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = CONFIG_PATH.with_suffix(".tmp")
    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(config, file, indent=4)
    temp_path.replace(CONFIG_PATH)


def validate_config(config):
    if not isinstance(config, dict):
        return ["Configuration must be a JSON object."]

    errors = []

    business_name = config.get("business_name")
    if not isinstance(business_name, str) or not business_name.strip():
        errors.append("Business name is required.")

    sales_file = config.get("sales_file", "")
    if not isinstance(sales_file, str) or not sales_file.strip() or not resolve_sales_file_path(sales_file).is_file():
        errors.append("Sales file does not exist.")

    currency = config.get("currency")
    if not isinstance(currency, str) or not currency.strip():
        errors.append("Currency is required.")

    sender_email = config.get("sender_email", "")
    if not is_valid_email(sender_email):
        errors.append("Invalid sender email.")

    recipient_email = config.get("recipient_email", "")
    recipients = parse_recipients(recipient_email) if isinstance(recipient_email, str) else []
    if not recipients or not all(is_valid_email(email) for email in recipients):
        errors.append("Invalid recipient email.")

    mapping = config.get("column_mapping", {})
    required_fields = {"transaction_id", "item_name", "quantity_sold", "price", "stock_on_hand", "restock_level"}

    if not isinstance(mapping, dict):
        errors.append("Column mapping must be a JSON object.")
    else:
        missing_fields = required_fields - set(mapping)
        if missing_fields:
            errors.append(f"Missing column mappings: {', '.join(sorted(missing_fields))}")

        values = list(mapping.values())
        valid_values = [value for value in values if isinstance(value, str) and value.strip()]

        if any(not isinstance(value, str) or not value.strip() for value in values):
            errors.append("Column mapping names cannot be empty.")

        if len(valid_values) != len(set(valid_values)):
            errors.append("Duplicate CSV column mappings are not allowed.")

    date_column = config.get("date_column", "")
    if not isinstance(date_column, str):
        errors.append("Date column must be text.")
    elif date_column.strip() and isinstance(mapping, dict) and date_column in mapping.values():
        errors.append("The date column cannot also be used for another field.")

    if config.get("report_period", "All data") not in PERIODS:
        errors.append(f"Report period must be one of: {', '.join(PERIODS)}.")

    smtp_host = config.get("smtp_host", "")
    smtp_port = config.get("smtp_port")
    smtp_security = config.get("smtp_security", "")
    smtp_username = config.get("smtp_username", "")

    if not isinstance(smtp_host, str) or not smtp_host.strip():
        errors.append("SMTP host is required.")

    if not isinstance(smtp_port, int) or isinstance(smtp_port, bool) or not 1 <= smtp_port <= 65535:
        errors.append("SMTP port must be between 1 and 65535.")

    if not isinstance(smtp_security, str) or smtp_security.strip().upper() not in ["STARTTLS", "SSL"]:
        errors.append("SMTP security must be STARTTLS or SSL.")

    if not isinstance(smtp_username, str):
        errors.append("SMTP username must be text.")

    return errors