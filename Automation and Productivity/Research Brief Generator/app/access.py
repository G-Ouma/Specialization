"""One shared password for the online version, so strangers can't spend the owner's API credits.

On your own computer no password is needed. Online (Render sets RENDER), the app stays locked until APP_PASSWORD is set.
"""
import hashlib
import hmac
import os
import time
from collections import deque

COOKIE = "research_brief_session"
SESSION_SECONDS = 30 * 24 * 60 * 60
SHORTEST_PASSWORD = 10
TRIES_PER_MINUTE = 10

wrong_tries: deque[float] = deque()


def is_online() -> bool:
    return bool(os.getenv("RENDER"))


def password() -> str:
    return (os.getenv("APP_PASSWORD") or "").strip()


def setup_problem() -> str:
    """Why nobody can sign in yet, or blank."""
    if is_online() and len(password()) < SHORTEST_PASSWORD:
        return f"This site is locked until its owner sets APP_PASSWORD, with at least {SHORTEST_PASSWORD} characters."
    return ""


def needs_password() -> bool:
    return is_online() or bool(password())


def signature(expires: str) -> str:
    # The key comes from the password, so changing the password signs everyone out
    key = hashlib.sha256(f"research-brief-session:{password()}".encode()).digest()
    return hmac.new(key, expires.encode(), hashlib.sha256).hexdigest()


def new_session() -> str:
    expires = str(int(time.time()) + SESSION_SECONDS)
    return f"{expires}.{signature(expires)}"


def valid_session(value: str | None) -> bool:
    if not value or setup_problem():
        return False
    expires, _, signed = value.partition(".")
    if not hmac.compare_digest(signed.encode(), signature(expires).encode()):
        return False
    return int(expires) > time.time()


def too_many_tries() -> bool:
    while wrong_tries and wrong_tries[0] < time.time() - 60:
        wrong_tries.popleft()
    return len(wrong_tries) >= TRIES_PER_MINUTE


def right_password(given: str) -> bool:
    if hmac.compare_digest(given.strip().encode(), password().encode()):
        return True
    wrong_tries.append(time.time())
    return False
