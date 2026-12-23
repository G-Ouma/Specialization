import pytest
from fastapi.testclient import TestClient

from app import access, server, storage

PASSWORD = "a long password"


@pytest.fixture
def online(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("APP_PASSWORD", PASSWORD)
    access.wrong_tries.clear()
    with TestClient(server.app, base_url="https://testserver") as client:
        yield client


PRIVATE = [
    ("GET", "/api/setup"), ("GET", "/api/briefs"), ("POST", "/api/briefs"), ("GET", "/api/briefs/1"), ("DELETE", "/api/briefs/1"),
    ("GET", "/api/briefs/1/download/pdf"), ("POST", "/api/briefs/1/questions"),
]


@pytest.mark.parametrize("method, path", PRIVATE)
def test_nothing_is_open_without_signing_in(online, method, path):
    storage.add_brief("Private topic", {})
    assert online.request(method, path, json={"topic": "X"} if method == "POST" else None).status_code == 401


def test_every_api_address_is_covered_by_the_test_above():
    paths = {route.path.replace("{brief_id}", "1").replace("{kind}", "pdf") for route in server.app.routes if route.path.startswith("/api/")}
    assert paths == {path for _, path in PRIVATE} | {"/api/session"}


def test_the_right_password_opens_it_until_sign_out(online):
    assert online.post("/api/session", json={"password": "wrong"}).status_code == 401
    reply = online.post("/api/session", json={"password": PASSWORD})
    cookie = reply.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie and PASSWORD not in cookie
    assert online.get("/api/briefs").status_code == 200
    online.delete("/api/session")
    assert online.get("/api/briefs").status_code == 401


def test_guessing_is_slowed_down(online):
    for _ in range(access.TRIES_PER_MINUTE):
        online.post("/api/session", json={"password": "wrong"})
    assert online.post("/api/session", json={"password": PASSWORD}).status_code == 429


def test_online_without_a_proper_password_stays_locked(online, monkeypatch):
    for value in ("", "short"):
        monkeypatch.setenv("APP_PASSWORD", value)
        assert online.post("/api/session", json={"password": value}).status_code == 503
        assert online.get("/api/briefs").status_code == 401
        assert "APP_PASSWORD" in online.get("/api/session").json()["problem"]


def test_sessions_cannot_be_forged_and_end(online, monkeypatch):
    good = access.new_session()
    assert access.valid_session(good)
    for bad in (None, "", "x", "9999999999.", "9999999999.abc", "9" + good, "é.é"):
        assert not access.valid_session(bad)
    monkeypatch.setattr(access.time, "time", lambda: float(good.split(".")[0]) + 1)
    assert not access.valid_session(good)


def test_a_new_password_signs_everyone_out(online, monkeypatch):
    old = access.new_session()
    monkeypatch.setenv("APP_PASSWORD", "another password")
    assert not access.valid_session(old)


def test_no_password_is_needed_on_your_own_computer():
    with TestClient(server.app) as client:
        assert client.get("/api/session").json() == {"needs_password": False, "problem": "", "signed_in": True}
        assert client.get("/api/briefs").status_code == 200
