from datetime import date
from unittest.mock import MagicMock

import pandas as pd
import pytest

import main
from app import report_job
from app.config import BASE_DIR
from app.credentials import save_password


def valid_config(**overrides):
    return {
        "sales_file": "data/sales.csv",
        "column_mapping": {},
        "currency": "KES",
        "sender_email": "sender@example.com",
        "recipient_email": "owner@example.com, manager@example.com",
        "business_name": "My Store",
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_username": "",
        "smtp_security": "STARTTLS",
        **overrides,
    }


@pytest.fixture
def stub_report(monkeypatch):
    monkeypatch.setattr(report_job, "validate_config", lambda config: [])
    generate = MagicMock(return_value={"metrics": {}, "low_stock": pd.DataFrame(), "period": "All sales in the file"})
    monkeypatch.setattr(report_job, "generate_sales_report", generate)
    monkeypatch.setattr(report_job, "generate_html_report", lambda *args: "<html>Report</html>")
    monkeypatch.setattr(report_job, "generate_text_report", lambda *args: "Report")
    send = MagicMock()
    monkeypatch.setattr(report_job, "send_email", send)
    return generate, send


def test_send_report_now_builds_and_sends(stub_report):
    generate, send = stub_report
    save_password("sender@example.com", "saved-password")

    recipients = report_job.send_report_now(valid_config())

    assert recipients == ["owner@example.com", "manager@example.com"]
    generate.assert_called_once_with(BASE_DIR / "data/sales.csv", {}, None, None)
    args, kwargs = send.call_args
    assert args[0] == "sender@example.com"
    assert args[1] == "saved-password"
    assert args[2] == ["owner@example.com", "manager@example.com"]
    assert args[3].startswith("Daily Sales Report - ")
    assert kwargs["smtp_host"] == "smtp.gmail.com"
    assert kwargs["text_content"] == "Report"
    assert kwargs["sender_name"] == "My Store Reports"


def test_send_report_now_uses_smtp_username_for_password(stub_report):
    _, send = stub_report
    save_password("login-name", "login-password")

    report_job.send_report_now(valid_config(smtp_username="login-name"))

    assert send.call_args.args[1] == "login-password"


def test_send_report_now_falls_back_to_env_password(stub_report, monkeypatch):
    _, send = stub_report
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "env-password")

    report_job.send_report_now(valid_config())

    assert send.call_args.args[1] == "env-password"


def test_send_report_now_requires_a_password(stub_report):
    _, send = stub_report

    with pytest.raises(ValueError, match="No email password saved"):
        report_job.send_report_now(valid_config())
    send.assert_not_called()


def test_send_report_now_rejects_invalid_config(monkeypatch):
    monkeypatch.setattr(report_job, "validate_config", lambda config: ["Invalid sender email.", "Invalid recipient email."])
    send = MagicMock()
    monkeypatch.setattr(report_job, "send_email", send)

    with pytest.raises(ValueError, match="Invalid sender email.\nInvalid recipient email."):
        report_job.send_report_now(valid_config())
    send.assert_not_called()


def test_send_report_now_loads_saved_config_by_default(stub_report, monkeypatch):
    monkeypatch.setattr(report_job, "load_config", lambda: valid_config(recipient_email="solo@example.com"))
    save_password("sender@example.com", "pw")

    assert report_job.send_report_now() == ["solo@example.com"]


def test_main_prints_recipients(monkeypatch, capsys):
    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "send_report_now", lambda: ["owner@example.com", "manager@example.com"])

    main.main()

    assert "Recipient: owner@example.com, manager@example.com" in capsys.readouterr().out


def test_main_propagates_errors(monkeypatch):
    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "send_report_now", MagicMock(side_effect=ValueError("Invalid configuration.")))

    with pytest.raises(ValueError, match="Invalid configuration."):
        main.main()


def test_report_date_range_ignores_period_without_date_column():
    assert report_job.report_date_range(valid_config(report_period="Today")) is None


def test_report_date_range_uses_saved_period(monkeypatch):
    monkeypatch.setattr(report_job, "period_range", lambda period: (period, period))
    config = valid_config(date_column="Date", report_period="This week")

    assert report_job.report_date_range(config) == ("This week", "This week")
    assert report_job.report_date_range(config, period="Today") == ("Today", "Today")


def test_report_date_range_prefers_custom_range():
    custom = (date(2026, 12, 1), date(2026, 12, 5))

    assert report_job.report_date_range(valid_config(), custom_range=custom) == custom


def test_send_report_now_filters_by_period(stub_report, monkeypatch):
    generate, _ = stub_report
    save_password("sender@example.com", "pw")
    custom = (date(2026, 12, 1), date(2026, 12, 5))

    report_job.send_report_now(valid_config(date_column="Date"), custom_range=custom)

    generate.assert_called_once_with(BASE_DIR / "data/sales.csv", {}, "Date", custom)


from app import history


def test_successful_send_is_saved_in_history(stub_report):
    save_password("sender@example.com", "pw")

    report_job.send_report_now(valid_config())

    [saved] = history.list_reports()
    assert saved["status"] == "sent"
    assert saved["recipients"] == "owner@example.com, manager@example.com"
    assert saved["period"] == "All sales in the file"
    assert history.get_report(saved["id"])["html"] == "<html>Report</html>"


def test_failed_send_is_saved_with_a_readable_error(stub_report):
    _, send = stub_report
    send.side_effect = ConnectionRefusedError()
    save_password("sender@example.com", "pw")

    with pytest.raises(ConnectionRefusedError):
        report_job.send_report_now(valid_config())

    [saved] = history.list_reports()
    assert saved["status"] == "failed"
    assert saved["error"] == "Could not connect to smtp.gmail.com:587. Check the SMTP host, port and security setting."


def test_missing_password_is_saved_as_failed(stub_report):
    with pytest.raises(ValueError):
        report_job.send_report_now(valid_config())

    assert history.list_reports()[0]["error"].startswith("No email password saved")


def test_invalid_settings_are_not_saved_in_history(monkeypatch):
    monkeypatch.setattr(report_job, "validate_config", lambda config: ["Invalid sender email."])

    with pytest.raises(ValueError):
        report_job.send_report_now(valid_config())

    assert history.list_reports() == []


def test_history_errors_do_not_hide_a_successful_send(stub_report, monkeypatch):
    save_password("sender@example.com", "pw")
    monkeypatch.setattr(history, "record_report", MagicMock(side_effect=OSError("disk full")))

    assert report_job.send_report_now(valid_config()) == ["owner@example.com", "manager@example.com"]


def test_send_report_now_uses_the_chosen_sender_name(stub_report):
    _, send = stub_report
    save_password("sender@example.com", "saved-password")

    report_job.send_report_now(valid_config(sender_name="Gerald at My Store"))

    assert send.call_args.kwargs["sender_name"] == "Gerald at My Store"
