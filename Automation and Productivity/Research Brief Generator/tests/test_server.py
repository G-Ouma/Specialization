import pytest
from fastapi.testclient import TestClient

import main
from app import server, storage, writer
from app.config import BriefError


class RunNow:
    def submit(self, job, *arguments):
        job(*arguments)


@pytest.fixture
def client(monkeypatch, brief):
    monkeypatch.setattr(server, "workers", RunNow())
    monkeypatch.setattr(server, "create_brief", lambda topic, options, progress: brief)
    with TestClient(server.app) as client:
        yield client


def test_request_read_download_and_delete(client):
    brief_id = client.post("/api/briefs", json={"topic": " Mini-grids  in Kenya ", "sites": ["https://knbs.or.ke/x"]}).json()["id"]
    saved = client.get(f"/api/briefs/{brief_id}").json()
    assert (saved["status"], saved["topic"], saved["options"]["sites"]) == ("ready", "Mini-grids in Kenya", ["knbs.or.ke"])
    assert saved["brief"]["findings"][0]["support"] == "Draws on 2 websites"
    for kind, start in (("pdf", b"%PDF"), ("word", b"PK"), ("markdown", b"# ")):
        reply = client.get(f"/api/briefs/{brief_id}/download/{kind}")
        assert reply.content.startswith(start) and "mini-grids-in-kenya" in reply.headers["content-disposition"]
    assert client.delete(f"/api/briefs/{brief_id}").status_code == 204
    assert client.get(f"/api/briefs/{brief_id}").status_code == 404
    assert client.get("/api/briefs").json() == []


@pytest.mark.parametrize("error, shown", [(BriefError("Tavily refused the API key."), "Tavily refused"), (KeyError("secret"), "Something unexpected")])
def test_failures_are_saved_with_a_clear_message(client, monkeypatch, error, shown):
    def fail(*arguments):
        raise error

    monkeypatch.setattr(server, "create_brief", fail)
    brief_id = client.post("/api/briefs", json={"topic": "X"}).json()["id"]
    saved = client.get(f"/api/briefs/{brief_id}").json()
    assert saved["status"] == "failed" and shown in saved["error"] and "secret" not in saved["error"]


@pytest.mark.parametrize("request_body", [{"topic": "  "}, {"topic": "x" * 301}, {"topic": "X", "depth": "huge"}, {"topic": "X", "sites": ["not a site"]}])
def test_bad_requests_are_refused(client, request_body):
    assert client.post("/api/briefs", json=request_body).status_code == 422


def test_missing_keys_are_reported(client, monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY")
    assert client.get("/api/setup").json()["problem"] == "Set TAVILY_API_KEY in the .env file in the repository root, then restart the app."
    reply = client.post("/api/briefs", json={"topic": "X"})
    assert reply.status_code == 503 and "TAVILY_API_KEY" in reply.json()["detail"]


def test_questions_are_answered_and_kept(client, monkeypatch):
    brief_id = client.post("/api/briefs", json={"topic": "X"}).json()["id"]
    monkeypatch.setattr(writer, "answer_question", lambda question, brief: {"answered": True, "text": "Yes [1].", "problems": []})
    assert client.post(f"/api/briefs/{brief_id}/questions", json={"question": "Is it?"}).json()["text"] == "Yes [1]."
    assert client.get(f"/api/briefs/{brief_id}").json()["questions"][0]["question"] == "Is it?"
    assert client.post(f"/api/briefs/{brief_id}/questions", json={"question": " "}).status_code == 422


def test_unfinished_briefs_cannot_be_used_and_are_failed_on_restart(client):
    brief_id = storage.add_brief("Half done", {})
    assert client.get(f"/api/briefs/{brief_id}/download/pdf").status_code == 409
    assert client.delete(f"/api/briefs/{brief_id}").status_code == 409
    storage.fail_interrupted()
    assert "closed before" in client.get(f"/api/briefs/{brief_id}").json()["error"]


def test_the_page_and_its_files_load(client):
    assert "Research Brief Generator" in client.get("/").text
    for path in ("/static/app.js", "/static/brief.js", "/static/helpers.js", "/static/style.css", "/fonts/BriefSans-Regular.ttf"):
        assert client.get(path).status_code == 200


def test_command_line_saves_each_format(monkeypatch, tmp_path, brief, capsys):
    monkeypatch.setattr(main, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(main, "create_brief", lambda topic, options, progress: brief)
    assert main.main(["Mini-grids", "--format", "pdf", "markdown", "--site", "knbs.or.ke"]) == 0
    assert {path.suffix for path in (tmp_path / "output").iterdir()} == {".pdf", ".md"}
    assert main.main(["Mini-grids", "--site", "bad site"]) == 1
    assert "doesn't look like a website" in capsys.readouterr().err
