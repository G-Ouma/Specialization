import pytest

from backend.proposal_generator import generate_proposal


def analysis(working_days=5, needs_scoping=False):
    return {
        "problem": "Weekly sales reports are prepared manually.",
        "effort_estimate": {
            "working_days": working_days,
            "needs_scoping": needs_scoping,
        },
    }


def test_returns_proposal_and_includes_pricing(fake_gemini):
    client = fake_gemini("  A short proposal.  ")

    assert generate_proposal("brief", analysis()) == "A short proposal."
    prompt = client.calls[0]["contents"]
    assert "CALCULATED PROJECT COMMERCIAL TERMS" in prompt
    assert "Proposed delivery duration: 8 working days" in prompt


def test_no_pricing_when_scoping_needed(fake_gemini):
    client = fake_gemini("A short proposal.")

    generate_proposal("brief", analysis(needs_scoping=True))
    prompt = client.calls[0]["contents"]
    assert "PRICING STATUS: NOT YET AVAILABLE" in prompt
    assert "CALCULATED PROJECT COMMERCIAL TERMS" not in prompt


def test_no_pricing_without_effort_estimate(fake_gemini):
    client = fake_gemini("A short proposal.")

    generate_proposal("brief", {"problem": "unclear"})
    assert "PRICING STATUS: NOT YET AVAILABLE" in client.calls[0]["contents"]


def test_retries_once_when_too_long(fake_gemini):
    client = fake_gemini("word " * 250, "Now it fits.")

    assert generate_proposal("brief", analysis()) == "Now it fits."
    assert len(client.calls) == 2
    assert "REVISION REQUIRED" in client.calls[1]["contents"]


def test_fails_after_two_long_attempts(fake_gemini):
    fake_gemini("word " * 250, "word " * 250)

    with pytest.raises(RuntimeError, match="within 200 words"):
        generate_proposal("brief", analysis())


def test_empty_response_raises(fake_gemini):
    fake_gemini("")

    with pytest.raises(RuntimeError, match="empty proposal"):
        generate_proposal("brief", analysis())


def test_missing_api_key_raises(gemini_env, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")

    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        generate_proposal("brief", analysis())
