import sys
from pathlib import Path

import pytest

# Make the "backend" package importable as it is when the app runs.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeClient:
    """Stands in for google.genai.Client and replays canned responses."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.models = self

    def __call__(self, api_key=None):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        return FakeResponse(self.responses.pop(0))


@pytest.fixture
def gemini_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")


@pytest.fixture
def fake_gemini(monkeypatch, gemini_env):
    """Patch the Gemini client in both modules; call with the responses to return."""

    def install(*responses):
        client = FakeClient(responses)
        monkeypatch.setattr("backend.brief_analyzer.genai.Client", client)
        monkeypatch.setattr("backend.proposal_generator.genai.Client", client)
        return client

    return install
