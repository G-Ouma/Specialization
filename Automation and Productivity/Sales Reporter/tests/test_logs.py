import logging
import sys
from unittest.mock import MagicMock

import pandas as pd
import pytest

import main
from app import logs, report_job
from app.credentials import save_password


def read_log():
    for handler in logging.getLogger().handlers:
        handler.flush()
    return logs.log_path().read_text(encoding="utf-8")


def test_setup_logging_writes_to_the_log_file():
    path = logs.setup_logging()

    logging.getLogger("sales_reporter.test").info("hello from the test")

    assert path == logs.log_path()
    assert path.parent.name == "logs"
    line = read_log().strip()
    assert "INFO" in line and "sales_reporter.test: hello from the test" in line


def test_setup_logging_twice_adds_one_handler():
    logs.setup_logging()
    logs.setup_logging()

    logging.getLogger("twice").warning("only once")

    assert read_log().count("only once") == 1


def test_setup_logging_follows_a_moved_log_folder(tmp_path, monkeypatch):
    logs.setup_logging()
    monkeypatch.setattr(logs, "LOG_DIR", tmp_path / "elsewhere")

    logs.setup_logging()
    logging.getLogger("moved").info("in the new folder")

    assert "in the new folder" in (tmp_path / "elsewhere" / logs.LOG_FILE_NAME).read_text(encoding="utf-8")


def test_setup_logging_rotates_large_files():
    logs.setup_logging()
    handler = next(h for h in logging.getLogger().handlers if h.get_name() == logs._HANDLER_NAME)

    assert handler.maxBytes == logs.MAX_BYTES
    assert handler.backupCount == logs.BACKUP_COUNT


def test_setup_logging_returns_none_when_the_folder_cannot_be_made(tmp_path, monkeypatch):
    blocker = tmp_path / "a-file"
    blocker.write_text("not a folder")
    monkeypatch.setattr(logs, "LOG_DIR", blocker / "logs")

    assert logs.setup_logging() is None


def test_crash_logging_writes_the_traceback():
    logs.setup_logging()
    sys.excepthook = lambda *args: None
    logs.install_crash_logging()

    try:
        raise RuntimeError("boom")
    except RuntimeError:
        sys.excepthook(*sys.exc_info())

    text = read_log()
    assert "CRITICAL" in text and "Unexpected error" in text
    assert "RuntimeError: boom" in text and "Traceback" in text


@pytest.fixture
def stub_send(monkeypatch):
    monkeypatch.setattr(report_job, "validate_config", lambda config: [])
    monkeypatch.setattr(report_job, "generate_sales_report", lambda *args: {"metrics": {}, "low_stock": pd.DataFrame(), "period": "Today"})
    monkeypatch.setattr(report_job, "generate_html_report", lambda *args: "<html></html>")
    monkeypatch.setattr(report_job, "generate_text_report", lambda *args: "")
    send = MagicMock()
    monkeypatch.setattr(report_job, "send_email", send)
    return send


CONFIG = {
    "sales_file": "data/sales.csv", "column_mapping": {}, "currency": "KES", "business_name": "Shop",
    "sender_email": "sender@example.com", "recipient_email": "a@example.com, b@example.com",
    "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_username": "", "smtp_security": "STARTTLS",
}


def test_a_sent_report_is_logged_without_the_password(stub_send):
    logs.setup_logging()
    save_password("sender@example.com", "secret-password")

    report_job.send_report_now(dict(CONFIG))

    text = read_log()
    assert "Report sent to 2 recipient(s), period: Today" in text
    assert "secret-password" not in text


def test_a_failed_report_is_logged(stub_send):
    logs.setup_logging()

    with pytest.raises(ValueError):
        report_job.send_report_now(dict(CONFIG))

    assert "Report not sent: No email password saved" in read_log()


def test_incomplete_settings_are_logged(monkeypatch):
    logs.setup_logging()
    monkeypatch.setattr(report_job, "validate_config", lambda config: ["Invalid sender email."])

    with pytest.raises(ValueError):
        report_job.send_report_now(dict(CONFIG))

    assert "settings incomplete: Invalid sender email." in read_log()


def test_command_line_run_sets_up_the_log(monkeypatch):
    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "send_report_now", lambda: ["a@example.com"])

    main.main()

    assert "Sending report from the command line" in read_log()
