from unittest.mock import MagicMock, patch, ANY

import pytest

import smtplib
import socket

from app.email_service import build_message, send_email, test_smtp_connection, describe_email_error, CONNECTION_TIMEOUT_SECONDS


@patch("app.email_service.smtplib.SMTP")
def test_send_email_starttls(mock_smtp):
    mock_server = MagicMock()
    mock_smtp.return_value.__enter__.return_value = mock_server

    send_email("sender@example.com", "test-password", "recipient@example.com", "Daily Sales Report", "<h1>Sales Report</h1>")

    mock_smtp.assert_called_once_with("smtp.gmail.com", 587, timeout=CONNECTION_TIMEOUT_SECONDS)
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

    mock_smtp_ssl.assert_called_once_with("mail.example.com", 465, context=ANY, timeout=CONNECTION_TIMEOUT_SECONDS)
    mock_server.login.assert_called_once_with("sender@example.com", "test-password")
    mock_server.send_message.assert_called_once()


@patch("app.email_service.smtplib.SMTP_SSL")
@patch("app.email_service.smtplib.SMTP")
def test_send_email_rejects_invalid_security(mock_smtp, mock_smtp_ssl):
    with pytest.raises(ValueError, match="SMTP security must be STARTTLS or SSL"):
        send_email("sender@example.com", "test-password", "recipient@example.com", "Report", "<h1>Report</h1>", smtp_security="NONE")

    mock_smtp.assert_not_called()
    mock_smtp_ssl.assert_not_called()

@patch("app.email_service.smtplib.SMTP")
def test_send_email_to_several_recipients(mock_smtp):
    mock_server = MagicMock()
    mock_smtp.return_value.__enter__.return_value = mock_server

    send_email("sender@example.com", "pw", "a@example.com; b@example.com,", "Report", "<p>Hi</p>")

    message = mock_server.send_message.call_args[0][0]
    assert message["To"] == "a@example.com, b@example.com"


@patch("app.email_service.smtplib.SMTP")
def test_smtp_connection_logs_in_without_sending(mock_smtp):
    mock_server = MagicMock()
    mock_smtp.return_value.__enter__.return_value = mock_server

    test_smtp_connection("smtp.gmail.com", 587, "starttls", "user@example.com", "pw")

    mock_server.starttls.assert_called_once_with(context=ANY)
    mock_server.login.assert_called_once_with("user@example.com", "pw")
    mock_server.send_message.assert_not_called()


@patch("app.email_service.smtplib.SMTP_SSL")
def test_smtp_connection_raises_login_errors(mock_smtp_ssl):
    mock_server = MagicMock()
    mock_server.login.side_effect = smtplib.SMTPAuthenticationError(535, b"bad credentials")
    mock_smtp_ssl.return_value.__enter__.return_value = mock_server

    with pytest.raises(smtplib.SMTPAuthenticationError):
        test_smtp_connection("smtp.gmail.com", 465, "SSL", "user@example.com", "wrong")


@pytest.mark.parametrize("error,expected", [
    (smtplib.SMTPAuthenticationError(535, b"bad"), "Login failed"),
    (smtplib.SMTPRecipientsRefused({}), "refused the recipient"),
    (socket.gaierror("no host"), "Could not find smtp.example.com"),
    (TimeoutError(), "Timed out connecting to smtp.example.com:587"),
    (ConnectionRefusedError(), "Could not connect to smtp.example.com:587"),
    (ValueError("Something else"), "Something else"),
])
def test_describe_email_error(error, expected):
    assert expected in describe_email_error(error, "smtp.example.com", 587)


def test_message_has_headers_spam_filters_expect():
    message = build_message("shop@gmail.com", ["owner@example.com"], "Daily Sales Report", "<p>Hi</p>", "Hi", "Ouma Stores Reports")

    assert message["From"] == "Ouma Stores Reports <shop@gmail.com>"
    assert message["Date"]
    assert message["Message-ID"].endswith("@gmail.com>")
    assert message.get_body(preferencelist=("plain",)).get_content().strip() == "Hi"
    assert message.get_body(preferencelist=("html",)).get_content().strip() == "<p>Hi</p>"


def test_message_without_sender_name_uses_bare_address():
    message = build_message("shop@gmail.com", ["owner@example.com"], "Report", "<p>Hi</p>")

    assert message["From"] == "shop@gmail.com"
    assert "HTML" in message.get_body(preferencelist=("plain",)).get_content()


@patch("app.email_service.smtplib.SMTP")
def test_send_email_passes_text_and_sender_name(mock_smtp):
    mock_server = MagicMock()
    mock_smtp.return_value.__enter__.return_value = mock_server

    send_email("shop@gmail.com", "pw", "owner@example.com", "Report", "<p>Hi</p>", text_content="Plain report", sender_name="Ouma Stores Reports")

    message = mock_server.send_message.call_args[0][0]
    assert message["From"] == "Ouma Stores Reports <shop@gmail.com>"
    assert message.get_body(preferencelist=("plain",)).get_content().strip() == "Plain report"
