import pytest
import main

from app.config import BASE_DIR
from unittest.mock import MagicMock


def test_main_successful_workflow(monkeypatch):
    config = {
        "sales_file": "data/sales.csv",
        "column_mapping": {},
        "currency": "KES",
        "sender_email": "sender@example.com",
        "recipient_email": "recipient@example.com",
        "business_name": "My Store",
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "smtp_username": "",
        "smtp_security": "STARTTLS"
    }
    report = {"metrics": {"total_revenue": 5000}, "low_stock": []}

    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "load_config", lambda: config)
    monkeypatch.setattr(main, "validate_config", lambda config: [])
    mock_generate_report = MagicMock(return_value=report)
    monkeypatch.setattr(main, "generate_sales_report", mock_generate_report)
    monkeypatch.setattr(main, "generate_html_report", lambda *args: "<html>Report</html>")
    monkeypatch.setattr(main, "send_email", lambda *args, **kwargs: None)
    monkeypatch.setattr(main.os, "getenv", lambda key: "test-password")
    monkeypatch.setattr(main, "get_password", lambda username: "saved-password")

    main.main()

    mock_generate_report.assert_called_once_with(BASE_DIR / "data/sales.csv", config["column_mapping"])


def test_main_rejects_invalid_config(monkeypatch):
    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "load_config", lambda: {})
    monkeypatch.setattr(main, "validate_config", lambda config: ["Invalid configuration."])

    with pytest.raises(ValueError, match="Invalid configuration."):
        main.main()


def test_main_uses_env_password_when_no_saved_password(monkeypatch):
    monkeypatch.setattr(main, "load_dotenv", lambda: None)
    monkeypatch.setattr(main, "load_config", lambda: {
        "sales_file": "data/sales.csv", "column_mapping": {}, "currency": "KES",
        "sender_email": "sender@example.com", "recipient_email": "recipient@example.com",
        "business_name": "My Store", "smtp_host": "smtp.gmail.com", "smtp_port": 587,
        "smtp_username": "", "smtp_security": "STARTTLS"
    })
    monkeypatch.setattr(main, "validate_config", lambda config: [])
    monkeypatch.setattr(main, "get_password", lambda username: None)
    monkeypatch.setattr(main.os, "getenv", lambda key: "env-password")
    monkeypatch.setattr(main, "generate_sales_report", lambda *args: {"metrics": {}, "low_stock": []})
    monkeypatch.setattr(main, "generate_html_report", lambda *args: "<html>Report</html>")
    mock_send = MagicMock()
    monkeypatch.setattr(main, "send_email", mock_send)

    main.main()

    assert mock_send.call_args.args[1] == "env-password"