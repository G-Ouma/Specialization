import smtplib
import socket
import ssl
from contextlib import contextmanager
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from app.config import parse_recipients

CONNECTION_TIMEOUT_SECONDS = 20


@contextmanager
def _open_smtp(smtp_host, smtp_port, smtp_security):
    """Open an SMTP connection secured with SSL or STARTTLS."""
    security = smtp_security.upper()
    context = ssl.create_default_context()

    if security == "SSL":
        with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=CONNECTION_TIMEOUT_SECONDS) as server:
            yield server
    elif security == "STARTTLS":
        with smtplib.SMTP(smtp_host, smtp_port, timeout=CONNECTION_TIMEOUT_SECONDS) as server:
            server.starttls(context=context)
            yield server
    else:
        raise ValueError("SMTP security must be STARTTLS or SSL.")


def build_message(sender, recipients, subject, html_content, text_content=None, sender_name=None):
    """Build a multipart email with the headers spam filters expect from a real mail client."""
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((sender_name, sender)) if sender_name else sender
    message["To"] = ", ".join(recipients)
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid(domain=sender.rpartition("@")[2] or None)
    message.set_content(text_content or "This report is best viewed in an email app that shows HTML.")
    message.add_alternative(html_content, subtype="html")
    return message


def send_email(sender, app_password, recipient, subject, html_content, smtp_host="smtp.gmail.com", smtp_port=587, smtp_security="STARTTLS", smtp_username=None, text_content=None, sender_name=None):
    recipients = parse_recipients(recipient) if isinstance(recipient, str) else list(recipient)
    message = build_message(sender, recipients, subject, html_content, text_content, sender_name)

    with _open_smtp(smtp_host, smtp_port, smtp_security) as server:
        server.login(smtp_username or sender, app_password)
        server.send_message(message)


def test_smtp_connection(smtp_host, smtp_port, smtp_security, username, app_password):
    """Connect and log in without sending anything. Raises on failure."""
    with _open_smtp(smtp_host, smtp_port, smtp_security) as server:
        server.login(username, app_password)


# Stop pytest from collecting the helper above as a test.
test_smtp_connection.__test__ = False


def describe_email_error(error, smtp_host="", smtp_port=""):
    """Turn an SMTP or network exception into a message a shop owner can act on."""
    server = f"{smtp_host}:{smtp_port}" if smtp_host else "the mail server"

    if isinstance(error, smtplib.SMTPAuthenticationError):
        return "Login failed. Check the email address and App Password."
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return "The mail server refused the recipient address. Check the recipient email."
    if isinstance(error, smtplib.SMTPSenderRefused):
        return "The mail server refused the sender address. Check the sender email."
    if isinstance(error, (socket.timeout, TimeoutError)):
        return f"Timed out connecting to {server}. Check your internet connection and the SMTP host and port."
    if isinstance(error, socket.gaierror):
        return f"Could not find {smtp_host or 'the mail server'}. Check the SMTP host name and your internet connection."
    if isinstance(error, ssl.SSLError):
        return f"Secure connection to {server} failed. Try the other security option (STARTTLS uses port 587, SSL uses 465)."
    if isinstance(error, (ConnectionError, OSError, smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected)):
        return f"Could not connect to {server}. Check the SMTP host, port and security setting."
    return str(error) or error.__class__.__name__
