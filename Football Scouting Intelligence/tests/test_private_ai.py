import json

import httpx
import pytest

from app import assistant
from app.ai_checks import invented_facts, missing_data_note
from app.assistant import AssistantError, chat, tool_arguments
from app.database import TestSessionLocal
from app.models import AIUsage
from app.private_ai import PrivateAI
from app.verdict import write_verdict
from tests.test_assistant import strikers  # noqa: F401


def says(content=None, **calls):
    """One reply from the model server; calls are tool names with their arguments."""
    message = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = [
            {"id": f"call-{name}", "type": "function",
             "function": {"name": name, "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments)}}
            for name, arguments in calls.items()
        ]
    return httpx.Response(200, json={"choices": [{"message": message}], "usage": {"prompt_tokens": 100, "completion_tokens": 20}})


def server(*replies, **options):
    """A client whose server gives these replies in order, and the requests it received."""
    replies, requests = list(replies), []

    def handle(request):
        requests.append(request)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    return PrivateAI("http://model.test/v1", "test-model", transport=httpx.MockTransport(handle), **options), requests


def ask(client, question="who scores most?"):
    return chat([{"role": "user", "content": question}], client, session_factory=TestSessionLocal)


def test_our_own_model_runs_the_same_tools(strikers):  # noqa: F811
    client, requests = server(
        says(find_players={"role": "goalscorer", "nationality": "null"}),
        says("<think>Easy one.</think>Chat Finisher is the pick.\n>> Open Chat Finisher's report"),
        key="secret", reasoning="none",
    )
    result = ask(client)

    assert result["reply"] == "Chat Finisher is the pick."
    assert result["suggestions"] == ["Open Chat Finisher's report"]
    assert result["actions"][0]["role"] == "goalscorer"
    assert result["actions"][0]["nationality"] is None

    first, second = [json.loads(request.content) for request in requests]
    assert str(requests[0].url) == "http://model.test/v1/chat/completions"
    assert requests[0].headers["authorization"] == "Bearer secret"
    assert first["model"] == "test-model" and first["reasoning_effort"] == "none"
    assert first["messages"][0]["role"] == "system"
    assert second["messages"][-1]["tool_call_id"] == "call-find_players"
    assert "Chat Finisher" in second["messages"][-1]["content"]

    with TestSessionLocal() as session:
        rows = session.query(AIUsage).filter_by(model="test-model").all()
        assert [(row.input_tokens, row.output_tokens) for row in rows] == [(100, 20), (100, 20)]


@pytest.mark.parametrize("name, arguments, problem", [
    ("find_players", {"role": "striker"}, "role can't be 'striker'"),
    ("find_players", {}, "role is missing"),
    ("find_players", {"role": "goalscorer", "minimum_games": "lots"}, "whole number"),
    ("find_players", '{"role": ', "Expecting value"),
    ("find_players", ["goalscorer"], "JSON object"),
    ("delete_players", {}, "Unknown tool"),
])
def test_wrong_tool_calls_go_back_to_the_model(name, arguments, problem):
    client, requests = server(says(**{name: arguments}), says("Let me try again."))

    assert ask(client)["reply"] == "Let me try again."
    assert problem in json.loads(json.loads(requests[1].content)["messages"][-1]["content"])["error"]


def test_loose_values_are_tidied():
    tidy = tool_arguments("find_players", {"role": "goalscorer", "minimum_games": "20", "hidden_gems": "true", "position": ""})
    assert (tidy["minimum_games"], tidy["hidden_gems"], tidy["position"]) == (20, True, None)


@pytest.mark.parametrize("reply", [httpx.ConnectError("down"), httpx.Response(500), httpx.Response(200, text="oops"), httpx.Response(200, json={"choices": []})])
def test_a_broken_server_is_explained(reply):
    client, _ = server(reply)
    with pytest.raises(AssistantError) as problem:
        ask(client)
    assert problem.value.status_code == 503
    assert "own server" in str(problem.value)


def test_an_empty_answer_is_not_saved():
    client, requests = server(says(""), says("Here you go."))
    assert "another way" in ask(client)["reply"]
    assert ask(client)["reply"] == "Here you go."
    assert len(requests) == 2


def test_outside_services_are_never_used_when_our_own_is_set(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "key")
    monkeypatch.delenv("AI_ASSISTANT", raising=False)

    monkeypatch.setenv("PRIVATE_AI_URL", "http://model.test/v1")
    monkeypatch.delenv("PRIVATE_AI_MODEL", raising=False)
    assert assistant.ai_provider() is None
    assert assistant.make_client() is None

    monkeypatch.setenv("PRIVATE_AI_MODEL", "test-model")
    assert assistant.ai_provider() == "private"
    assert assistant.model_name() == "test-model"
    assert isinstance(assistant.make_client(), PrivateAI)


def test_the_written_verdict_uses_our_own_model(strikers):  # noqa: F811
    client, requests = server(says("Sign Chat Finisher first."))
    result = write_verdict(["Chat Finisher"], client, needs=["goalscorer"], session_factory=TestSessionLocal)

    assert result == {"verdict": "Sign Chat Finisher first."}
    assert "tools" not in json.loads(requests[0].content)
    with TestSessionLocal() as session:
        assert session.query(AIUsage).filter_by(kind="verdict", model="test-model").count() == 1


SOURCES = '{"name": "Harry Kane", "league": "Premier League", "goals": 25, "goals_per_90": 0.72, "percentile": 88.6} Zlatan Ibrahimović'


@pytest.mark.parametrize("text, invented", [
    ("Harry Kane scored 25 goals, about 0.7 a game, and beats 89% of strikers.", []),
    ("Try Zlatan Ibrahimovic first. The Premier League has the top 3. Open Harry Kane's report.", []),
    ("Kylian Mbappé is the pick, then Harry Winks.", ["Kylian Mbappé", "Harry Winks"]),
    ("Harry Kane scored 31 goals.", ["31"]),
    ("Harry Kane is 25 years old.", ["25 years old"]),
    ("Left‑footed strikers: Harry Kane.", ["Left‑footed"]),
    ("Our data doesn’t have who is left-footed. Harry Kane is the best scorer.", []),
])
def test_invented_facts_are_spotted(text, invented):
    assert invented_facts(text, SOURCES) == invented


def test_an_age_the_scout_mentioned_may_be_repeated():
    assert invented_facts("Our data doesn't have age, so I can't check under 23 or 23 years old.", SOURCES + " under 23", "a striker under 23") == []


def test_an_invented_answer_gets_one_chance_then_is_left_out():
    client, requests = server(says("Kylian Mbappé is perfect."), says(find_players={"role": "goalscorer"}), says("Chat Finisher is the pick."))
    assert ask(client)["reply"] == "Chat Finisher is the pick."
    assert "Kylian Mbappé" in json.loads(requests[1].content)["messages"][-1]["content"]

    client, requests = server(says("Kylian Mbappé is perfect."), says("Kylian Mbappé, I'm sure."), says("Here you go."))
    assert "couldn't back up" in ask(client, "who is best?")["reply"]
    assert ask(client, "who is best?")["reply"] == "Here you go."  # the apology was not saved


@pytest.mark.parametrize("question, missing", [
    ("a cheap young striker under 23", "ages or prices or wages"),
    ("a left-footed full-back", "preferred feet"),
    ("a striker who played under 20 games", None),
    ("compare Ashley Young with James Milner", None),
])
def test_the_scout_is_told_what_we_could_not_check(question, missing):
    note = missing_data_note(question, "Here are three good options.")
    assert (f"doesn't have {missing}," in note) if missing else note == ""
    assert missing_data_note(question, "Our data doesn't cover that, but here are three.") == ""
