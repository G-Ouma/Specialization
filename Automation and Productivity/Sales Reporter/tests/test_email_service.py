from unittest.mock import MagicMock, patch, ANY

import pytest

from app.email_service import send_email


@patch("app.email_service.smtplib.SMTP")
def test_send_email_starttls(mock_smtp):
    mock_server = MagicMock()
    mock_smtp.return_value.__enter__.return_value = mock_server

    send_email("sender@example.com", "test-password", "recipient@example.com", "Daily Sales Report", "<h1>Sales Report</h1>")

    mock_smtp.assert_called_once_with("smtp.gmail.com", 587)
    mock_server.starttls.assert_called_once_with(context=ANY)
    mock_server.login.assert_called_once_with("sender@example.com", "test-password")
    mock_server.send_message.assert_called_once()

    message = mock_server.send_message.call_args[0][0]

    assert message["From"] == "sender@example.com"
    assert message["To"] == "recipient@example.com"
    assert message["Subject"] == "Daily Sales Report"
    assert message.get_body(preferencelist=("html",)).get_content().strip() == "<h1>Sales Report</h1>"


@patch("app.email_service.smtplib.SMTP_SSL")
def test_send_email_ssl(mock_smtp_ssl):
    mock_server = MagicMock()
    mock_smtp_ssl.return_value.__enter__.return_value = mock_server

    send_email("sender@example.com", "test-password", "recipient@example.com", "Daily Sales Report", "<h1>Sales Report</h1>", smtp_host="mail.example.com", smtp_port=465, smtp_security="SSL")

    mock_smtp_ssl.assert_called_once_with("mail.example.com", 465, context=ANY)
    mock_server.login.assert_called_once_with("sender@example.com", "test-password")
    mock_server.send_message.assert_called_once()


@patch("app.email_service.smtplib.SMTP_SSL")
@patch("app.email_service.smtplib.SMTP")
def test_send_email_rejects_invalid_security(mock_smtp, mock_smtp_ssl):
    with pytest.raises(ValueError, match="SMTP security must be STARTTLS or SSL"):
        send_email("sender@example.com", "test-password", "recipient@example.com", "Report", "<h1>Report</h1>", smtp_security="NONE")

    mock_smtp.assert_not_called()
    mock_smtp_ssl.assert_not_called()