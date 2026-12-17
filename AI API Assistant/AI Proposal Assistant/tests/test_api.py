from fastapi.testclient import TestClient

from backend import main

client = TestClient(main.app)


def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert "running" in response.json()["message"]


def test_generate_returns_analysis_and_proposal(monkeypatch):
    monkeypatch.setattr(main, "analyze_brief", lambda text: {"problem": text})
    monkeypatch.setattr(main, "generate_proposal", lambda text, a: "Proposal")

    response = client.post("/process", json={"mode": "generate", "text": "Need a bot"})

    assert response.status_code == 200
    assert response.json() == {
        "mode": "generate",
        "analysis": {"problem": "Need a bot"},
        "proposal": "Proposal",
    }


def test_blank_text_rejected():
    response = client.post("/process", json={"mode": "generate", "text": "   "})
    assert response.status_code == 400


def test_unknown_mode_rejected():
    response = client.post("/process", json={"mode": "review", "text": "Something"})
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid mode selected."


def test_upstream_failure_returns_502(monkeypatch):
    def boom(text):
        raise ValueError("Gemini down")

    monkeypatch.setattr(main, "analyze_brief", boom)

    response = client.post("/process", json={"mode": "generate", "text": "Need a bot"})

    assert response.status_code == 502
    assert "Gemini down" in response.json()["detail"]
