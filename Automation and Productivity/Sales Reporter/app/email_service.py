import smtplib
import ssl
from email.message import EmailMessage


def send_email(sender, app_password, recipient, subject, html_content, smtp_host="smtp.gmail.com", smtp_port=587, smtp_security="STARTTLS", smtp_username=None):
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content("Your sales report is available in HTML format.")
    message.add_alternative(html_content, subtype="html")

    username = smtp_username or sender
    context = ssl.create_default_context()

    if smtp_security.upper() == "SSL":
        with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context) as server:
            server.login(username, app_password)
            server.send_message(message)
    elif smtp_security.upper() == "STARTTLS":
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls(context=context)
            server.login(username, app_password)
            server.send_message(message)
    else:
        raise ValueError("SMTP security must be STARTTLS or SSL.")