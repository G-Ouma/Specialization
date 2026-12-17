import os
from datetime import datetime

from app.config import load_config, validate_config, resolve_sales_file_path, parse_recipients
from app.credentials import get_password
from app.email_service import send_email
from app.report_template import generate_html_report
from app.reporting import generate_sales_report, period_range


def smtp_login_name(config):
    """The account name used to log in to SMTP and to look up the saved password."""
    return config.get("smtp_username") or config.get("sender_email", "")


def find_app_password(config):
    """Return the saved password from the system keyring, else GMAIL_APP_PASSWORD from .env."""
    username = smtp_login_name(config)
    saved = get_password(username) if username else None
    return saved or os.getenv("GMAIL_APP_PASSWORD")


def report_date_range(config, period=None, custom_range=None):
    """The (start, end) dates to report on: a custom range, a named period, or None for all data."""
    if custom_range is not None:
        return custom_range
    if not config.get("date_column"):
        return None
    return period_range(period or config.get("report_period", "All data"))


def send_report_now(config=None, period=None, custom_range=None):
    """Build the report from the configured CSV and email it. Returns the recipient list.

    period is a name such as "Today" (default: the saved report_period); custom_range is a
    (start, end) pair of dates and wins over period.
    """
    config = config if config is not None else load_config()

    errors = validate_config(config)
    if errors:
        raise ValueError("\n".join(errors))

    report = generate_sales_report(
        resolve_sales_file_path(config["sales_file"]),
        config["column_mapping"],
        config.get("date_column") or None,
        report_date_range(config, period, custom_range),
    )
    html_content = generate_html_report(report["metrics"], report["low_stock"], config["currency"], config["business_name"], report["period"])

    app_password = find_app_password(config)
    if not app_password:
        raise ValueError("No email password saved. Add your App Password on the Email Settings page.")

    recipients = parse_recipients(config["recipient_email"])
    report_date = datetime.now().strftime("%d %B %Y")

    send_email(
        config["sender_email"],
        app_password,
        recipients,
        f"Daily Sales Report - {report_date}",
        html_content,
        smtp_host=config["smtp_host"],
        smtp_port=config["smtp_port"],
        smtp_security=config["smtp_security"],
        smtp_username=config["smtp_username"]
    )

    return recipients
