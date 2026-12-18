"""How customers reach the seller. Fill these in before selling: the Help page and the Licence page show them."""

SUPPORT_PHONE = ""  # e.g. "+254 7xx xxx xxx" (calls and WhatsApp)
SUPPORT_EMAIL = ""
WEBSITE = "https://g-ouma.github.io/Specialization/"


def contact_lines():
    """The ways to get help, one per line, or a fallback when nothing is filled in yet."""
    lines = []
    if SUPPORT_PHONE:
        lines.append(f"Phone / WhatsApp: {SUPPORT_PHONE}")
    if SUPPORT_EMAIL:
        lines.append(f"Email: {SUPPORT_EMAIL}")
    return lines or ["Contact the person or shop that sold you this copy."]


APP_PASSWORD_PAGE = "https://myaccount.google.com/apppasswords"
APP_PASSWORD_HELP_ARTICLE = "https://support.google.com/accounts/answer/185833"

# Gmail won't accept your normal password from an app, so this is where most people get stuck.
APP_PASSWORD_STEPS = [
    "On a phone or computer, sign in to the Gmail account the reports will be sent from.",
    "Turn on <b>2-Step Verification</b>: open <a href='https://myaccount.google.com/security'>myaccount.google.com/security</a>, "
    "choose 2-Step Verification and follow the steps. App Passwords only appear once this is on.",
    f"Open <a href='{APP_PASSWORD_PAGE}'>myaccount.google.com/apppasswords</a> and sign in again if asked.",
    "Type a name you'll recognise, such as <b>Sales Reporter</b>, and click <b>Create</b>.",
    "Google shows a 16-letter password in a yellow box. Copy it (the spaces don't matter).",
    "In this app, paste it into <b>App Password</b> on the Email Settings page, click <b>Save Email Settings</b>, "
    "then <b>Test Connection</b>.",
]

APP_PASSWORD_TROUBLE = (
    "Can't find App Passwords? 2-Step Verification is probably off, or a work or school account's administrator "
    "has blocked them. Changing your Google password cancels all App Passwords, so create a new one afterwards. "
    f"Google's own guide: <a href='{APP_PASSWORD_HELP_ARTICLE}'>Sign in with app passwords</a>."
)


def app_password_steps_html(link_colour=""):
    """The steps as an HTML numbered list, with links coloured to match the theme."""
    style = f" style='color: {link_colour};'" if link_colour else ""
    items = "".join(f"<li>{step}</li>" for step in APP_PASSWORD_STEPS).replace("<a href=", f"<a{style} href=")
    return f"<ol style='margin-left:-20px'>{items}</ol>"
