"""The record of use: when, who, which address, how it went and how long it took.

It never holds what people typed: no search words, player names, chat messages or network addresses.
Look up a request by the number the page or the X-Request-ID header showed:

    python -m app.gateway.record 3f9a1c20b7de
"""
import hashlib
import hmac
import ipaddress
import os
import sys
from datetime import datetime, timedelta, timezone

from app.database import DATABASE_URL, SessionLocal
from app.models import APILimit, APIRequest

KEEP_DAYS = 30
# Must stay the same after a restart, or every visitor would get a new day's share. The database address
# holds a password, so a hash of it is a secret we already have.
SECRET = hashlib.sha256(f"gateway {os.getenv('GATEWAY_SECRET') or DATABASE_URL}".encode()).digest()


def client_address(scope):
    """Where a request comes from.

    Behind a proxy every connection comes from the proxy, so a header holds the real address. It must be
    one the proxy always sets itself, or visitors could make one up. Render's proxy sets CF-Connecting-IP.
    """
    header = os.getenv("CLIENT_ADDRESS_HEADER", "CF-Connecting-IP" if os.getenv("RENDER") else "")
    if header:
        for name, value in scope["headers"]:
            if name == header.lower().encode("latin-1"):
                return value.decode("latin-1")
    return scope["client"][0] if scope.get("client") else "unknown"


def visitor_label(address):
    """A label that tells visitors apart. The secret keeps anyone from working back to the address."""
    return "visitor:" + hmac.new(SECRET, one_visitor(address).encode(), hashlib.sha256).hexdigest()[:16]


def one_visitor(address):
    """An IPv6 connection owns a whole /64 block and can change address within it, so the block is the visitor."""
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return address
    return str(ipaddress.ip_network((parsed, 64), strict=False)) if parsed.version == 6 else address


def save(**details):
    with SessionLocal() as session:
        session.add(APIRequest(**details))
        session.commit()


def find(request_id, session_factory=None):
    with (session_factory or SessionLocal)() as session:
        return session.query(APIRequest).filter(APIRequest.request_id == request_id.strip()).first()


def delete_old(session_factory=None):
    """Drop records older than KEEP_DAYS, and limits that have ended. Runs each time the app starts (app/prepare_database.py)."""
    oldest = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
    with (session_factory or SessionLocal)() as session:
        deleted = session.query(APIRequest).filter(APIRequest.created_at < oldest).delete()
        session.query(APILimit).filter(APILimit.resets_at < datetime.now(timezone.utc)).delete()
        session.commit()
    return deleted


def describe(row):
    return (f"{row.created_at:%Y-%m-%d %H:%M:%S %Z}  {row.caller}  {row.method} {row.path}  "
            f"{row.status}  {row.duration_ms} ms")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m app.gateway.record REQUEST_NUMBER")
    found = find(sys.argv[1])
    print(describe(found) if found else "No request with that number.")
