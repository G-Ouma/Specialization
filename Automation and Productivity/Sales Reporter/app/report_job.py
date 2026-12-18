import logging
import os
from datetime import datetime

from app.config import load_config, validate_config, resolve_sales_file_path, parse_recipients, sender_display_name
from app.credentials import get_password
from app import history
from app.email_service import send_email, describe_email_error
from app.errors import friendly_error
from app.licence import check_can_send
from app.report_template import add_todos_to_report, generate_html_report, generate_html_todo_email, generate_text_report, generate_text_todo_email
from app.todos import open_todos
from app.reporting import generate_sales_report, period_range

ALL_SALES = "All sales in the file"

logger = logging.getLogger(__name__)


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


def report_subject(period_text, with_todos=False, now=None):
    """Name the report after the period it covers, so a morning report on Yesterday says yesterday's date."""
    title = "Sales Report and To-do List" if with_todos else "Daily Sales Report"
    if period_text and period_text != ALL_SALES:
        return f"{title} - {period_text}"
    return f"{title} - {(now or datetime.now()).strftime('%d %B %Y')}"


def send_report_now(config=None, period=None, custom_range=None, todos=None):
    """Build the report from the configured CSV and email it. Returns the recipient list.

    period is a name such as "Today" (default: the saved report_period); custom_range is a
    (start, end) pair of dates and wins over period. todos, a list of task texts, puts the
    to-do list at the top of the same email.
    """
    config = config if config is not None else load_config()

    errors = validate_config(config)
    if errors:
        logger.warning("Report not sent, settings incomplete: %s", "; ".join(errors))
        raise ValueError("\n".join(errors))

    try:
        check_can_send(config)
    except ValueError as error:
        logger.warning("Report not sent: %s", error)
        raise

    try:
        report = generate_sales_report(
            resolve_sales_file_path(config["sales_file"]),
            config["column_mapping"],
            config.get("date_column") or None,
            report_date_range(config, period, custom_range),
        )
    except Exception as error:
        # A missing or locked sales file is an OSError too; keep it from being reported as a mail-server problem.
        logger.error("Report not sent, could not read the sales file: %s", error)
        raise ValueError(friendly_error(error)) from error
    report_parts = (report["metrics"], report["low_stock"], config["currency"], config["business_name"], report["period"])
    html_content = generate_html_report(*report_parts)
    text_content = generate_text_report(*report_parts)
    if todos is not None:
        html_content, text_content = add_todos_to_report(html_content, text_content, todos)
    recipients = parse_recipients(config["recipient_email"])
    subject = report_subject(report["period"], with_todos=todos is not None)

    def record(status, error=""):
        try:
            history.record_report(
                status,
                period=report["period"],
                recipients=recipients,
                subject=subject,
                currency=config["currency"],
                metrics=report["metrics"],
                low_stock_count=len(report["low_stock"]),
                error=error,
                html=html_content,
            )
        except Exception:
            logger.exception("Could not save the report to Report History")
            # History is a convenience: never let it hide whether the email went out.
            pass

    try:
        deliver(config, recipients, subject, html_content, text_content)
    except Exception as error:
        message = str(error) if isinstance(error, ValueError) else describe_email_error(error, config["smtp_host"], config["smtp_port"])
        logger.error("Report not sent: %s", message)
        record(history.FAILED, message)
        raise

    logger.info("Report sent to %d recipient(s), period: %s", len(recipients), report["period"])
    record(history.SENT)
    return recipients


def deliver(config, recipients, subject, html_content, text_content):
    """Send one email with the saved account. Raises ValueError if no password is saved."""
    app_password = find_app_password(config)
    if not app_password:
        raise ValueError("No email password saved. Add your App Password on the Email Settings page.")
    send_email(
        config["sender_email"],
        app_password,
        recipients,
        subject,
        html_content,
        smtp_host=config["smtp_host"],
        smtp_port=config["smtp_port"],
        smtp_security=config["smtp_security"],
        smtp_username=config["smtp_username"],
        text_content=text_content,
        sender_name=sender_display_name(config),
    )


def email_setting_errors(config):
    """The settings problems that stop any email, leaving out sales-file ones (a to-do email doesn't need it)."""
    return [error for error in validate_config(config) if "email" in error.lower() or "smtp" in error.lower()]


def send_todo_reminder(config=None, todos=None):
    """Email the open to-do list. Returns the recipients, or [] when the list is empty (nothing is sent)."""
    config = config if config is not None else load_config()
    todos = todos if todos is not None else open_todos()
    if not todos:
        logger.info("To-do reminder skipped: the list is empty")
        return []
    errors = email_setting_errors(config)
    if errors:
        logger.warning("To-do reminder not sent, settings incomplete: %s", "; ".join(errors))
        raise ValueError("\n".join(errors))
    check_can_send(config)

    recipients = parse_recipients(config["recipient_email"])
    business_name = config.get("business_name", "My Business")
    subject = f"To-do List - {datetime.now():%d %B %Y}"
    try:
        deliver(config, recipients, subject, generate_html_todo_email(todos, business_name), generate_text_todo_email(todos, business_name))
    except Exception as error:
        message = str(error) if isinstance(error, ValueError) else describe_email_error(error, config["smtp_host"], config["smtp_port"])
        logger.error("To-do reminder not sent: %s", message)
        raise ValueError(message) from error
    logger.info("To-do reminder sent to %d recipient(s), %d task(s)", len(recipients), len(todos))
    return recipients
