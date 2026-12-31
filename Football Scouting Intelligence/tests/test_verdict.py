import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import assistant
from app.assistant import AssistantError, chat
from app.database import TestSessionLocal
from app.main import app, get_ai_client, get_session_factory
from app.models import AIAnswer, AIUsage, PlayerStatistics
from app.verdict import check_verdict, restore_names, write_verdict
from tests.test_assistant import ScriptedClient, ScriptedGemini, gemini_env, gemini_reply, reply, strikers, text, types  # noqa: F401

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal

GOOD = "Sign Chat Finisher first: one of the best scorers in the Chat League. Chat Header is the option for a more physical game."
NAMES = ["Chat Finisher", "Chat Header"]


def rows(table):
    with TestSessionLocal() as session:
        return session.query(table).count()


def test_verdict_uses_the_reports_and_is_saved():
    client = ScriptedClient(reply(text(GOOD)))
    result = write_verdict(NAMES, client, needs=["goalscorer"], extra="must press", session_factory=TestSessionLocal)
    assert result == {"verdict": GOOD}

    request = client.requests[0]
    sent = json.loads(request["messages"][0]["content"])
    assert "tools" not in request
    assert sent["club_needs"] == ["Goal-scoring forward"] and sent["club_words"] == "must press"
    assert [player["name"] for player in sent["players"]] == NAMES
    assert sent["players"][0]["ratings"]

    # Asking again answers from the saved copy: no turns are left in the script
    assert write_verdict(NAMES, client, needs=["goalscorer"], extra="must press", session_factory=TestSessionLocal) == result
    assert rows(AIUsage) == 1 and rows(AIAnswer) == 1

    # A different need is a different question
    other = ScriptedClient(reply(text(GOOD)))
    write_verdict(NAMES, other, needs=["target_man"], session_factory=TestSessionLocal)
    assert len(other.requests) == 1


def test_verdict_works_with_gemini(gemini_env):  # noqa: F811
    client = ScriptedGemini(gemini_reply(types.Part.from_text(text=GOOD)))
    assert write_verdict(NAMES, client, session_factory=TestSessionLocal)["verdict"] == GOOD
    with TestSessionLocal() as session:
        assert session.query(AIUsage).one().kind == "verdict"


@pytest.mark.parametrize("written", [
    "Sign Lionel Messi.",
    "Sign Chat Finisher, who scored 777 goals.",
    "",
])
def test_a_verdict_with_invented_content_is_not_used(written):
    with pytest.raises(AssistantError) as error:
        write_verdict(NAMES, ScriptedClient(reply(text(written))), session_factory=TestSessionLocal)
    assert error.value.status_code == 502
    assert rows(AIAnswer) == 0


def test_numbers_from_the_facts_are_allowed():
    facts = {"players": [{"name": "A B", "facts": ["18 goals in 1,800 minutes", "3.1 shots a game"]}]}
    check_verdict("A B has 18 goals, takes 3.1 shots a game and played 1800 minutes.", facts)
    check_verdict("A B is one of the best, with eighteen goals.", facts)
    for invented in ("A B has 19 goals.", "A B has nineteen goals.", "A B is in the top six percent.", "A B played twenty-two games."):
        with pytest.raises(ValueError):
            check_verdict(invented, facts)


@pytest.mark.parametrize("label", ["VERDICT: ", "Verdict - ", "**Our verdict:** "])
def test_a_label_at_the_start_is_removed(label):
    client = ScriptedClient(reply(text(label + GOOD)))
    assert write_verdict(NAMES, client, session_factory=TestSessionLocal)["verdict"] == GOOD


def test_claims_the_ratings_cannot_prove_are_written_again():
    unproven = GOOD + " The risk is that he relies entirely on service."
    client = ScriptedClient(reply(text(unproven)), reply(text(GOOD)))
    assert write_verdict(NAMES, client, session_factory=TestSessionLocal)["verdict"] == GOOD
    assert len(client.requests) == 2

    # Twice is enough: after that the scout is told, and nothing is saved
    client = ScriptedClient(reply(text(unproven)), reply(text(unproven)))
    with pytest.raises(AssistantError):
        write_verdict(NAMES, client, extra="another question", session_factory=TestSessionLocal)
    assert rows(AIAnswer) == 1


def test_only_skills_that_count_for_the_need_are_sent():
    def sent(**brief):
        client = ScriptedClient(reply(text(GOOD)))
        write_verdict(NAMES, client, session_factory=TestSessionLocal, **brief)
        player = json.loads(client.requests[0]["messages"][0]["content"])["players"][0]
        return {rating["skill"] for rating in player["ratings"]}, player["strengths"] + player["watch_outs"]

    skills, lines = sent(needs=["goalscorer"])
    assert skills == {"Scoring goals", "Shooting", "Getting into the box"}
    assert not any(line.startswith("Winning headers") for line in lines)

    # A playing style adds the skills it is known for
    assert sent(needs=["goalscorer"], styles=["target_man"])[0] == skills | {"Winning headers"}
    assert "Scoring goals" in sent(styles=["target_man"])[0]

    # No need picked, or the coach's own words: any skill can matter
    assert "Winning headers" in sent()[0]
    assert "Winning headers" in sent(needs=["goalscorer"], extra="good in the air")[0]


def test_the_wanted_playing_styles_are_sent():
    client = ScriptedClient(reply(text(GOOD)))
    write_verdict(NAMES, client, needs=["goalscorer"], styles=["inside_forward", "made_up"], session_factory=TestSessionLocal)
    sent = json.loads(client.requests[0]["messages"][0]["content"])
    assert sent["club_playing_styles"] == ["Inside forward: Cuts inside to shoot, dribble and set up goals."]

    # The same players and need with another style is a different question
    other = ScriptedClient(reply(text(GOOD)))
    write_verdict(NAMES, other, needs=["goalscorer"], styles=["target_man"], session_factory=TestSessionLocal)
    assert len(other.requests) == 1


def test_names_keep_their_accents():
    names = ["Ángel Di María", "Nolito"]
    assert restore_names("Angel Di Maria, not Nolito. Sign Angel Di Maria.", names) == "Ángel Di María, not Nolito. Sign Ángel Di María."
    assert restore_names("Sign Ángel Di María first.", names) == "Sign Ángel Di María first."


def test_verdict_endpoint_explains_problems(monkeypatch):
    web = TestClient(app)
    app.dependency_overrides[get_ai_client] = lambda: None
    assert web.post("/ai/verdict", json={"players": NAMES}).status_code == 503

    app.dependency_overrides[get_ai_client] = lambda: ScriptedClient(reply(text(GOOD)))
    assert web.post("/ai/verdict", json={"players": []}).status_code == 400
    assert web.post("/ai/verdict", json={"players": ["Nobody At All"]}).status_code == 404
    assert web.post("/ai/verdict", json={"players": NAMES}).json() == {"verdict": GOOD}

    # At the daily limit a saved verdict still works, a new one waits for tomorrow
    monkeypatch.setattr(assistant, "AI_DAILY_LIMIT", 0)
    assert web.post("/ai/verdict", json={"players": NAMES}).json() == {"verdict": GOOD}
    assert web.post("/ai/verdict", json={"players": NAMES[:1]}).status_code == 429


def ask(client, question="who scores most?", **options):
    return chat([{"role": "user", "content": question}], client, session_factory=TestSessionLocal, **options)


def test_a_repeated_question_uses_no_call():
    client = ScriptedClient(reply(text("Chat Finisher.\n>> Open Chat Finisher's report")))
    first = ask(client)
    assert ask(client) == first
    assert len(client.requests) == 1 and rows(AIUsage) == 1

    # The prompt check always asks the model
    live = ScriptedClient(reply(text("Asked again.")))
    assert ask(live, use_saved=False)["reply"] == "Asked again."


def test_new_data_and_old_answers_ask_again():
    ask(ScriptedClient(reply(text("Old answer."))))
    with TestSessionLocal() as session:
        session.query(PlayerStatistics).filter(PlayerStatistics.goals_per_90 == 0.2).delete()
        session.commit()
    assert ask(ScriptedClient(reply(text("New answer."))))["reply"] == "New answer."

    with TestSessionLocal() as session:
        session.query(AIAnswer).update({"created_at": datetime.now(timezone.utc) - timedelta(days=31)})
        session.commit()
    assert ask(ScriptedClient(reply(text("Fresh answer."))))["reply"] == "Fresh answer."
    assert rows(AIAnswer) == 1


def test_apologies_are_not_saved():
    assert ask(ScriptedClient(reply(stop_reason="refusal")))["reply"].startswith("Sorry")
    assert rows(AIAnswer) == 0
