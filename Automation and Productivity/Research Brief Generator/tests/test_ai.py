from types import SimpleNamespace

import pytest
from google.genai import errors
from pydantic import BaseModel

from app import ai
from app.config import BriefError


class Shape(BaseModel):
    text: str


def fake_client(monkeypatch, *replies):
    waiting = list(replies)

    def generate_content(**request):
        reply = waiting.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(text=reply)

    monkeypatch.setattr(ai, "make_client", lambda: SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))


def test_a_badly_formed_answer_is_asked_for_again(monkeypatch):
    fake_client(monkeypatch, '{"text": "cut o', '{"text": "good"}')
    assert ai.ask("p", Shape, "s").text == "good"


def test_two_bad_answers_are_an_error(monkeypatch):
    fake_client(monkeypatch, None, "nope")
    with pytest.raises(BriefError, match="usable answer"):
        ai.ask("p", Shape, "s")


@pytest.mark.parametrize("code, message, expected", [
    (429, "quota", "usage limit"), (403, "denied", "GEMINI_API_KEY"), (400, "API key not valid", "GEMINI_API_KEY"),
    (404, "no model", "GEMINI_MODEL"), (503, "overloaded", "busy"), (400, "Too long", "Too long"),
])
def test_gemini_errors_are_explained(monkeypatch, code, message, expected):
    fake_client(monkeypatch, errors.APIError(code, {"error": {"message": message}}))
    with pytest.raises(BriefError, match=expected):
        ai.ask("p", Shape, "s")


@pytest.mark.parametrize("library", ["httpx", "httpx2"])
def test_a_lost_connection_is_explained(monkeypatch, library):
    fake_client(monkeypatch, pytest.importorskip(library).ConnectError("no route"))
    with pytest.raises(BriefError, match="internet connection"):
        ai.ask("p", Shape, "s")


def test_the_real_client_accepts_our_settings():
    ai.make_client()
