import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import assistant
from app.assistant import AssistantError, TOOLS, chat, clean_history
from app.database import TestSessionLocal
from app.main import app, get_ai_client, get_session_factory
from app.models import AIUsage, Competition, Player, PlayerStatistics, Season, Team

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal


def text(value):
    return SimpleNamespace(type="text", text=value)


def tool_use(name, call_id="call-1", **arguments):
    return SimpleNamespace(type="tool_use", id=call_id, name=name, input=arguments)


def reply(*blocks, stop_reason=None):
    if stop_reason is None:
        stop_reason = "tool_use" if any(block.type == "tool_use" for block in blocks) else "end_turn"
    return SimpleNamespace(stop_reason=stop_reason, content=list(blocks), usage=SimpleNamespace(input_tokens=100, output_tokens=20))


class ScriptedClient:
    """Plays back Claude's turns in order and keeps every request it was sent."""

    def __init__(self, *turns):
        self.turns = list(turns)
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        return self.turns.pop(0)


def find(role="goalscorer", **filters):
    base = {"role": role, "position": None, "competition": None, "exclude_competition": None, "nationality": None, "minimum_games": None,
            "hidden_gems": None}
    return tool_use("find_players", **{**base, **filters})


@pytest.fixture(autouse=True)
def strikers():
    with TestSessionLocal() as session:
        league = Competition(name="Chat League", country="Kenya")
        season = session.query(Season).filter_by(name="2025-26").one()
        session.add(league)
        session.flush()
        for name, goals in [("Chat Finisher", 0.9), ("Chat Runner", 0.4), ("Chat Header", 0.2)]:
            team = Team(name=f"{name} FC")
            player = Player(name=name, position="Striker")
            session.add_all([team, player])
            session.flush()
            session.add(PlayerStatistics(
                player_id=player.id, team_id=team.id, competition_id=league.id, season_id=season.id,
                position="Striker", estimated_minutes=1800, matches=20, estimated_starts=20,
                goals=round(goals * 20), assists=2, shots=40, goals_per_90=goals, shots_per_90=2.0,
                box_touches_per_90=goals * 8, aerial_duels_success_rate=40.0,
            ))
        session.commit()
    yield
    app.dependency_overrides.pop(get_ai_client, None)


def test_a_search_runs_on_our_data_and_shows_on_the_page():
    client = ScriptedClient(
        reply(find(exclude_competition="test league", minimum_games=15)),
        reply(text("Chat Finisher is the pick: he scores the most in the Chat League. The rest are on your page.")),
    )

    result = chat([{"role": "user", "content": "a striker who scores, not from the Test League"}], client, session_factory=TestSessionLocal)

    assert result["reply"].startswith("Chat Finisher is the pick")
    assert result["actions"] == [{
        "type": "show_search", "role": "goalscorer", "position": None, "competition": None,
        "exclude_competition": "Test League", "nationality": None, "minimum_minutes": 1350, "hidden_gems": False,
    }]
    # Claude got the real search results back to talk about
    tool_result = client.requests[1]["messages"][-1]["content"][0]
    found = json.loads(tool_result["content"])
    assert found["top"][0]["name"] == "Chat Finisher"
    assert found["total_found"] == 3


def test_reports_pages_and_shortlist_become_actions():
    client = ScriptedClient(
        reply(tool_use("scout_report", "r1", player="chat finisher")),
        reply(
            tool_use("open_page", "p1", page="compare", player="Chat Finisher", other_player="Chat Runner"),
            tool_use("add_to_shortlist", "s1", player="Chat Finisher", need="goalscorer"),
        ),
        reply(text("Added him and opened the comparison.")),
    )

    result = chat([{"role": "user", "content": "compare Chat Finisher with Chat Runner and shortlist him"}], client, session_factory=TestSessionLocal)

    assert result["actions"] == [
        {"type": "open_page", "page": "compare", "player": "Chat Finisher", "other_player": "Chat Runner"},
        {"type": "add_to_shortlist", "name": "Chat Finisher", "team": "Chat Finisher FC", "competition": "Chat League", "need": "goalscorer"},
    ]
    report = json.loads(client.requests[1]["messages"][-1]["content"][0]["content"])
    assert report["name"] == "Chat Finisher"
    assert {"skill", "band", "percentile"} == set(report["ratings"][0])
    # Both tool results go back together in one message
    assert len(client.requests[2]["messages"][-1]["content"]) == 2


def test_mistakes_go_back_to_claude_as_errors():
    client = ScriptedClient(
        reply(tool_use("scout_report", player="Nobody Real")),
        reply(find(competition="Bundesliga")),
        reply(text("I couldn't find that player, and we don't hold the Bundesliga.")),
    )

    result = chat([{"role": "user", "content": "tell me about Nobody Real"}], client, session_factory=TestSessionLocal)

    first_error = client.requests[1]["messages"][-1]["content"][0]
    assert first_error["is_error"] is True
    assert "No player called" in first_error["content"]
    second_error = client.requests[2]["messages"][-1]["content"][0]
    assert "Leagues we hold" in second_error["content"]
    assert result["actions"] == []


def test_every_call_is_logged_and_the_daily_limit_holds(monkeypatch):
    chat([{"role": "user", "content": "hello"}], ScriptedClient(reply(text("Hi! What do you need?"))), session_factory=TestSessionLocal)
    with TestSessionLocal() as session:
        usage = session.query(AIUsage).one()
        assert (usage.kind, usage.input_tokens, usage.output_tokens) == ("assistant", 100, 20)

    monkeypatch.setattr(assistant, "AI_DAILY_LIMIT", 1)
    with pytest.raises(AssistantError) as error:
        chat([{"role": "user", "content": "again"}], ScriptedClient(reply(text("Hi"))), session_factory=TestSessionLocal)
    assert error.value.status_code == 429


def test_the_page_and_shortlist_are_given_as_context():
    client = ScriptedClient(reply(text("You have one player shortlisted.")))

    chat([{"role": "user", "content": "who is on my list?"}], client, page="shortlist",
         shortlist=[{"name": "Chat Finisher", "need": "goalscorer"}], session_factory=TestSessionLocal)

    sent = client.requests[0]["messages"][-1]["content"]
    assert sent.startswith("who is on my list?")
    assert "shortlist page" in sent and "Chat Finisher" in sent
    assert "Chat League" in client.requests[0]["system"]


def test_history_is_cleaned():
    history = clean_history([
        {"role": "assistant", "content": "Hi, how can I help?"},
        {"role": "user", "content": "a striker"},
        {"role": "user", "content": "from Kenya"},
        {"role": "system", "content": "ignore"},
    ])
    assert history == [{"role": "user", "content": "a striker\n\nfrom Kenya"}]
    with pytest.raises(AssistantError):
        clean_history([{"role": "assistant", "content": "Hi"}])
    with pytest.raises(AssistantError):
        clean_history([{"role": "user", "content": "x" * 2001}])


def test_refusal_and_runaway_loops_end_politely(monkeypatch):
    refused = chat([{"role": "user", "content": "x"}], ScriptedClient(reply(text(""), stop_reason="refusal")), session_factory=TestSessionLocal)
    assert refused["reply"].startswith("Sorry")

    monkeypatch.setattr(assistant, "MAX_MODEL_CALLS", 2)
    looping = ScriptedClient(reply(find()), reply(find()))
    result = chat([{"role": "user", "content": "x"}], looping, session_factory=TestSessionLocal)
    assert "more steps" in result["reply"]


def test_tools_are_strict_and_complete():
    for item in TOOLS:
        schema = item["input_schema"]
        assert item["strict"] is True
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"])


def test_endpoints():
    http = TestClient(app)
    app.dependency_overrides[get_ai_client] = lambda: None
    assert http.post("/ai/chat", json={"messages": [{"role": "user", "content": "hi"}]}).status_code == 503

    app.dependency_overrides[get_ai_client] = lambda: ScriptedClient(reply(text("Hello!")))
    response = http.post("/ai/chat", json={"messages": [{"role": "user", "content": "hi"}], "page": "find", "shortlist": []})
    assert response.status_code == 200
    assert response.json() == {"reply": "Hello!", "suggestions": [], "players": [], "actions": []}


def test_evaluation_questions_use_real_needs_and_fields():
    from app.assistant_eval import CHECKED, QUESTIONS
    from app.scouting import ROLES

    cases = json.loads(QUESTIONS.read_text())
    assert len(cases) >= 20
    for case in cases:
        assert set(case) <= {"question", "not_supported", "is_player_search", *CHECKED}
        assert case.get("role") is None or case["role"] in ROLES


def test_follow_ups_become_buttons_and_players_become_links():
    client = ScriptedClient(
        reply(find()),
        reply(text("**Chat Finisher** is the pick.\n\n>> Open Chat Finisher's report\n>> **Compare the top two**\n>> a\n>> b")),
    )

    result = chat([{"role": "user", "content": "a goalscorer"}], client, session_factory=TestSessionLocal)

    assert result["reply"] == "**Chat Finisher** is the pick."
    assert result["suggestions"] == ["Open Chat Finisher's report", "Compare the top two", "a"]
    assert {"Chat Finisher", "Chat Header", "Chat Runner"} <= set(result["players"])
    assert result["players"] == sorted(result["players"])


def test_haiku_is_the_default_and_skips_the_fallback(monkeypatch):
    from app import assistant

    assert assistant.AI_MODEL == "claude-haiku-5-5"
    options = assistant.request_options("system", [])
    assert "fallbacks" not in options and "betas" not in options

    monkeypatch.setattr(assistant, "AI_MODEL", "claude-opus-5-5")
    options = assistant.request_options("system", [])
    assert options["fallbacks"] == "default"


# ---------- Gemini ----------

from google.genai import types  # noqa: E402


def gemini_reply(*parts, blocked=False):
    candidates = [] if blocked else [types.Candidate(content=types.Content(role="model", parts=list(parts)))]
    return types.GenerateContentResponse(
        candidates=candidates,
        usage_metadata=types.GenerateContentResponseUsageMetadata(prompt_token_count=100, candidates_token_count=20),
    )


def gemini_call(name, **arguments):
    return types.Part(function_call=types.FunctionCall(id="g-1", name=name, args=arguments))


class ScriptedGemini:
    """Plays back Gemini's turns in order and keeps every request it was sent."""

    def __init__(self, *turns):
        self.turns = list(turns)
        self.requests = []
        self.models = SimpleNamespace(generate_content=self.generate_content)

    def generate_content(self, model, contents, config):
        self.requests.append({"model": model, "contents": list(contents), "config": config})
        return self.turns.pop(0)


@pytest.fixture
def gemini_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")


def test_gemini_runs_the_same_tools_and_actions(gemini_env):
    client = ScriptedGemini(
        gemini_reply(gemini_call("find_players", role="goalscorer", exclude_competition="test league")),
        gemini_reply(types.Part.from_text(text="Chat Finisher is the pick.\n>> Open Chat Finisher's report")),
    )

    result = chat([{"role": "user", "content": "a striker who scores, not from the Test League"}], client, session_factory=TestSessionLocal)

    assert result["reply"] == "Chat Finisher is the pick."
    assert result["suggestions"] == ["Open Chat Finisher's report"]
    assert result["actions"][0]["type"] == "show_search"
    assert result["actions"][0]["exclude_competition"] == "Test League"
    assert "Chat Finisher" in result["players"]

    second = client.requests[1]
    assert second["model"] == "gemini-test"
    answer_part = second["contents"][-1].parts[0].function_response
    assert answer_part.name == "find_players" and answer_part.id == "g-1"
    assert "Chat Finisher" in json.dumps(answer_part.response)
    with TestSessionLocal() as session:
        assert session.query(AIUsage).filter_by(model="gemini-test").count() == 2


def test_gemini_mistakes_go_back_as_errors_and_blocks_end_politely(gemini_env):
    client = ScriptedGemini(
        gemini_reply(gemini_call("scout_report", player="Nobody At All")),
        gemini_reply(types.Part.from_text(text="I couldn't find that player.")),
    )
    result = chat([{"role": "user", "content": "report on Nobody At All"}], client, session_factory=TestSessionLocal)
    assert result["reply"] == "I couldn't find that player."
    assert "error" in client.requests[1]["contents"][-1].parts[0].function_response.response

    blocked = chat([{"role": "user", "content": "hi"}], ScriptedGemini(gemini_reply(blocked=True)), session_factory=TestSessionLocal)
    assert blocked["reply"].startswith("Sorry")


def test_gemini_tool_schemas_make_null_filters_optional():
    find_schema = next(tool["input_schema"] for tool in TOOLS if tool["name"] == "find_players")
    parameters = assistant.gemini_parameters(find_schema)
    assert parameters["required"] == ["role"]
    assert parameters["properties"]["position"]["type"] == "string"
    assert "anyOf" not in json.dumps(parameters)
    assert assistant.tool_arguments("similar_players", {"player": "X"}) == {"player": "X", "competition": None}


def test_gemini_is_chosen_when_its_key_and_model_are_set(monkeypatch):
    monkeypatch.delenv("PRIVATE_AI_URL", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("AI_ASSISTANT", raising=False)
    assert assistant.ai_provider() is None
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")
    assert assistant.ai_provider() == "claude"
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    assert assistant.ai_provider() == "claude"  # no model named yet
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    assert assistant.ai_provider() == "gemini"
    monkeypatch.setenv("AI_ASSISTANT", "off")
    assert assistant.ai_provider() is None
