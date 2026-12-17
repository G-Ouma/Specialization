import json

import pytest

from backend.brief_analyzer import analyze_brief


def test_returns_parsed_json(fake_gemini):
    payload = {"problem": "Manual reports", "red_flags": []}
    client = fake_gemini(json.dumps(payload))

    assert analyze_brief("Automate my reports") == payload
    assert client.calls[0]["model"] == "test-model"
    assert client.calls[0]["contents"] == "Automate my reports"


def test_invalid_json_raises(fake_gemini):
    fake_gemini("not json")
    with pytest.raises(ValueError, match="invalid JSON"):
        analyze_brief("brief")


def test_empty_response_raises(fake_gemini):
    fake_gemini("")
    with pytest.raises(ValueError, match="empty response"):
        analyze_brief("brief")


@pytest.mark.parametrize("missing", ["GEMINI_API_KEY", "GEMINI_MODEL"])
def test_missing_settings_raise(gemini_env, monkeypatch, missing):
    monkeypatch.delenv(missing)
    with pytest.raises(ValueError, match=missing):
        analyze_brief("brief")
