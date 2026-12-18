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
