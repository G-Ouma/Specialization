from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.routing import Mount

from app.database import TestSessionLocal
from app.gateway import record
from app.gateway.layer import MAX_BODY_BYTES, Gateway
from app.gateway.rules import RULES
from app.main import app, get_ai_client, get_session_factory
from app.models import APIRequest

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def records():
    with TestSessionLocal() as session:
        return session.query(APIRequest).order_by(APIRequest.id).all()


def test_every_address_has_a_rule_and_every_rule_an_address():
    addresses = {
        f"{method} {route.path}"
        for route in app.routes if not isinstance(route, Mount)
        for method in route.methods - {"HEAD"}
    }
    assert addresses == set(RULES)


def test_a_request_can_be_found_by_its_number():
    response = client.get("/players/Rashid Moyo/report")
    found = record.find(response.headers["X-Request-ID"], TestSessionLocal)

    assert response.status_code == 200
    assert (found.method, found.path, found.status) == ("GET", "/players/{player_name}/report", 200)
    assert found.caller.startswith("visitor:")
    assert found.duration_ms >= 0
    assert "/players/{player_name}/report" in record.describe(found)


def test_the_record_leaves_out_what_people_type():
    client.get("/players/Rashid Moyo/report")
    client.get("/players", params={"name": "Rashid"})
    client.get("/players/suggest", params={"q": "Rashid"})

    saved = " ".join(str(vars(row)) for row in records())
    assert len(records()) == 3
    assert "Rashid" not in saved
    assert "testclient" not in saved  # the caller's network address in these tests


def test_refused_requests_are_recorded_with_their_result():
    assert client.get("/players/Nobody/report").status_code == 404
    assert client.get("/players", params={"limit": 5000}).status_code == 422
    assert [row.status for row in records()] == [404, 422]


def test_page_files_and_health_checks_are_numbered_but_not_recorded():
    for path in ("/", "/style.css", "/health", "/no-such-page"):
        assert client.get(path).headers["X-Request-ID"]
    assert records() == []


def test_the_caller_cannot_choose_the_number():
    response = client.get("/styles", headers={"X-Request-ID": "mine"})
    assert response.headers["X-Request-ID"] != "mine"


@pytest.mark.parametrize("pieces", [False, True])
def test_a_body_over_the_limit_never_reaches_the_app(pieces):
    def fail():
        raise AssertionError("the app was reached")

    app.dependency_overrides[get_ai_client] = fail
    try:
        body = b"x" * (MAX_BODY_BYTES + 1)
        # A body sent in pieces doesn't say its size first
        response = client.post("/ai/chat", content=iter([body[:60_000], body[60_000:]]) if pieces else body)
    finally:
        del app.dependency_overrides[get_ai_client]

    assert response.status_code == 413
    assert response.json() == {"detail": "That request is too large. The limit is 100 KB."}
    assert [(row.path, row.status) for row in records()] == [("/ai/chat", 413)]


@pytest.mark.parametrize("pieces", [False, True])
def test_a_body_at_the_limit_arrives_whole(pieces):
    small = FastAPI()
    small.add_middleware(Gateway)

    @small.post("/ai/chat")
    def size(body: dict):
        return len(body["text"])

    text = "x" * (MAX_BODY_BYTES - len('{"text":""}'))
    body = f'{{"text":"{text}"}}'.encode()
    assert len(body) == MAX_BODY_BYTES
    content = iter([body[:60_000], body[60_000:]]) if pieces else body
    response = TestClient(small).post("/ai/chat", content=content, headers={"Content-Type": "application/json"})
    assert response.json() == len(text)


def test_an_address_without_a_rule_is_closed():
    forgotten = FastAPI()
    forgotten.add_middleware(Gateway)

    @forgotten.get("/forgotten")
    def address():
        return "open"

    response = TestClient(forgotten).get("/forgotten")
    assert response.status_code == 403
    assert [(row.path, row.status) for row in records()] == [("/forgotten", 403)]


def test_a_crash_gives_the_number_and_is_recorded():
    broken = FastAPI()
    broken.add_middleware(Gateway)

    @broken.get("/styles")
    def crash():
        raise RuntimeError("secret detail")

    response = TestClient(broken, raise_server_exceptions=False).get("/styles")
    number = response.headers["X-Request-ID"]
    assert response.status_code == 500
    assert response.json() == {"detail": f"Sorry, something went wrong. Request number: {number}"}
    assert record.find(number, TestSessionLocal).status == 500


def test_a_failing_record_does_not_spoil_the_reply(monkeypatch):
    def fail(**details):
        raise RuntimeError("database is away")

    monkeypatch.setattr(record, "save", fail)
    assert client.get("/styles").status_code == 200


def test_visitors_are_told_apart_by_the_proxy_header_only_when_it_is_trusted(monkeypatch):
    def callers():
        with TestSessionLocal() as session:
            session.query(APIRequest).delete()
            session.commit()
        for address in ("203.0.113.1", "203.0.113.2", "203.0.113.1"):
            client.get("/styles", headers={"CF-Connecting-IP": address})
        return [row.caller for row in records()]

    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.delenv("CLIENT_ADDRESS_HEADER", raising=False)
    assert len(set(callers())) == 1

    monkeypatch.setenv("RENDER", "true")
    first, second, third = callers()
    assert first == third != second


def test_old_records_are_deleted():
    now = datetime.now(timezone.utc)
    with TestSessionLocal() as session:
        for number, days in (("old", 31), ("recent", 29)):
            session.add(APIRequest(request_id=number, caller="visitor:x", method="GET", path="/styles", status=200,
                                   duration_ms=1, created_at=now - timedelta(days=days)))
        session.commit()

    assert record.delete_old(TestSessionLocal) == 1
    assert [row.request_id for row in records()] == ["recent"]
