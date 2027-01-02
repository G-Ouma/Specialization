from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.routing import Mount

from app.database import TestSessionLocal
from app.gateway import limits, record
from app.gateway.layer import MAX_BODY_BYTES, Gateway
from app.gateway.rules import RULES
from app.main import app, get_ai_client, get_session_factory
from app.models import APILimit, APIRequest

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

        for kind, hours in (("ended", -1), ("running", 1)):
            session.add(APILimit(kind=kind, caller="visitor:x", count=1, resets_at=now + timedelta(hours=hours)))
        session.commit()

    assert record.delete_old(TestSessionLocal) == 1
    with TestSessionLocal() as session:
        assert [row.kind for row in session.query(APILimit)] == ["running"]
    assert [row.request_id for row in records()] == ["recent"]


@pytest.fixture
def from_address(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    return lambda address: {"CF-Connecting-IP": address}


def ask(headers):
    """An empty question: refused by the tool itself with a 400 or 503, so no AI is called."""
    return client.post("/ai/chat", json={"messages": []}, headers=headers)


def test_one_visitor_cannot_use_up_the_ai_for_everyone(from_address):
    first = from_address("203.0.113.1")
    assert all(ask(first).status_code != 429 for _ in range(20))

    refused = ask(first)
    assert refused.status_code == 429
    assert refused.json()["detail"] == (
        "You've reached the limit of 20 assistant answers a day. The rest of the app still works. Try again in 24 hours.")
    assert 86_000 < int(refused.headers["Retry-After"]) <= 86_400
    assert records()[-1].status == 429

    # The coach verdict shares the limit, and nothing else is affected
    assert client.post("/ai/verdict", json={"players": []}, headers=first).status_code == 429
    assert client.get("/players", headers=first).status_code == 200
    assert ask(from_address("203.0.113.2")).status_code != 429


def test_downloads_are_limited(from_address):
    visitor = from_address("203.0.113.1")
    assert [client.get("/players/table.csv", headers=visitor).status_code for _ in range(6)] == [200] * 5 + [429]


def test_searches_are_limited_until_the_minute_is_over(from_address, monkeypatch):
    visitor = from_address("203.0.113.1")
    assert [client.get("/styles", headers=visitor).status_code for _ in range(121)] == [200] * 120 + [429]
    assert client.get("/health", headers=visitor).status_code == 200
    assert client.get("/", headers=visitor).status_code == 200

    later = datetime.now(timezone.utc) + timedelta(seconds=61)
    monkeypatch.setattr(limits, "now", lambda: later)
    assert client.get("/styles", headers=visitor).status_code == 200


def test_a_new_day_starts_a_new_count(from_address, monkeypatch):
    visitor = from_address("203.0.113.1")
    for _ in range(21):
        last = ask(visitor)
    assert last.status_code == 429

    tomorrow = datetime.now(timezone.utc) + timedelta(hours=24, seconds=1)
    monkeypatch.setattr(limits, "now", lambda: tomorrow)
    assert ask(visitor).status_code != 429


def test_limits_can_be_switched_off(from_address, monkeypatch):
    monkeypatch.setenv("GATEWAY_LIMITS", "off")
    visitor = from_address("203.0.113.1")
    assert all(ask(visitor).status_code != 429 for _ in range(25))


def test_an_oversized_request_does_not_use_up_the_share(from_address):
    visitor = from_address("203.0.113.1")
    client.post("/ai/chat", content=b"x" * (MAX_BODY_BYTES + 1), headers=visitor)
    with TestSessionLocal() as session:
        assert session.query(APILimit).count() == 0


def test_changing_address_within_one_ipv6_connection_is_still_one_visitor():
    assert record.visitor_label("2001:db8:1:2::1") == record.visitor_label("2001:db8:1:2:aaaa::9")
    assert record.visitor_label("2001:db8:1:2::1") != record.visitor_label("2001:db8:1:3::1")
    assert record.visitor_label("203.0.113.1") != record.visitor_label("203.0.113.2")


@pytest.mark.parametrize("seconds, words", [(1, "1 second"), (59, "59 seconds"), (61, "2 minutes"), (3600, "1 hour"), (86_400, "24 hours")])
def test_waiting_times_in_words(seconds, words):
    assert limits.in_words(seconds) == words
