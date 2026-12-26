import pytest

from app import ai, research
from app.config import BriefError
from app.pipeline import Options, clean_sites, create_brief
from app.writer import Draft, Fix, Fixes, FollowUp, Doubt, Review, answer_question, tidy_draft


@pytest.fixture
def answers(monkeypatch, draft, sources):
    """Scripted AI answers by shape, and a search that returns the three test sources."""
    scripted = {
        "Plan": research.Plan(searches=[research.Search(question="How many?", query="mini-grids kenya")]),
        "Vetting": research.Vetting(pages=[]), "Draft": Draft(**draft), "Review": Review(doubts=[]), "Fixes": Fixes(fixes=[]),
    }
    asked = []

    def ask(prompt, shape, system):
        asked.append(shape.__name__)
        answer = scripted[shape.__name__]
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(ai, "ask", ask)
    monkeypatch.setattr(research, "call_tavily", lambda settings: {"results": [
        {"title": item["title"], "url": item["url"], "content": item["text"], "score": 0.9, "published_date": item["published"]} for item in sources
    ]})
    scripted["asked"] = asked
    return scripted


def test_a_clean_draft_needs_no_correction(answers):
    steps = []
    brief = create_brief("  Mini-grids   in Kenya ", Options(), lambda step, detail: steps.append(step))
    assert brief["topic"] == "Mini-grids in Kenya"
    assert brief["checks"] == {"claims": 4, "corrected": 0, "reviewed": True, "left": [], "left_out": []}
    assert brief["findings"][0]["sites"] == 2
    assert [source["cited"] for source in brief["sources"]] == [True, True, False]
    assert list(dict.fromkeys(steps)) == ["plan", "search", "write", "check"]
    assert "Fixes" not in answers["asked"]


def test_a_wrong_figure_is_corrected(answers, draft):
    answers["Draft"] = Draft(**{**draft, "summary": "Kenya plans 200 mini-grids [1]."})
    answers["Fixes"] = Fixes(fixes=[Fix(number=1, text="Kenya plans 113 mini-grids [Source 1].")])
    brief = create_brief("Mini-grids")
    assert brief["summary"] == "Kenya plans 113 mini-grids [1]."
    assert brief["checks"]["corrected"] == 1 and brief["checks"]["left"] == []


def test_a_sentence_no_source_supports_can_be_removed(answers, draft):
    answers["Draft"] = Draft(**{**draft, "summary": "Kenya plans 113 mini-grids [1]. Everyone loves them."})
    answers["Fixes"] = Fixes(fixes=[Fix(number=1, text="")])
    assert create_brief("Mini-grids")["summary"] == "Kenya plans 113 mini-grids [1]."


def test_what_cannot_be_corrected_is_shown_to_the_reader(answers, draft):
    answers["Draft"] = Draft(**{**draft, "summary": "Kenya plans 200 mini-grids [1]."})
    left = create_brief("Mini-grids")["checks"]["left"]
    assert left == [{"section": "Summary", "sentence": "Kenya plans 200 mini-grids [1].", "problem": "The figure 200 isn't in the cited source."}]


def test_a_claim_the_reviewer_doubts_stays_flagged_until_it_changes(answers):
    answers["Review"] = Review(doubts=[
        Doubt(claim=1, wrong_words="Kenya plans", reason="It says the project will build them."),
        Doubt(claim=2, wrong_words="45.2", reason="These words are in the source."),
        Doubt(claim=3, wrong_words="not in the claim", reason="So this doubt is ignored."),
        Doubt(claim=99, wrong_words="x", reason="No such claim."),
    ])
    left = create_brief("Mini-grids")["checks"]["left"]
    assert [item["problem"] for item in left] == ["The AI reviewer doubts “Kenya plans”. It says the project will build them."]

    answers["Fixes"] = Fixes(fixes=[Fix(number=1, text="A government project plans 113 mini-grids [1].")])
    assert create_brief("Mini-grids")["checks"]["left"] == []


def test_the_brief_survives_a_failed_review(answers):
    answers["Review"] = BriefError("busy")
    assert create_brief("Mini-grids")["checks"]["reviewed"] is False


def test_sources_are_numbered_in_the_order_they_are_cited(answers, draft):
    answers["Draft"] = Draft(**{**draft, "summary": "Income rose 45.2% [2].", "background": "Kenya plans 113 mini-grids [1, 7]. It is new [9]."})
    brief = create_brief("Mini-grids")
    assert [source["title"] for source in brief["sources"]] == ["Income study", "Energy report", "Unused page"]
    assert brief["summary"] == "Income rose 45.2% [1]."
    assert brief["background"] == "Kenya plans 113 mini-grids [2]. It is new."
    assert [item["sentence"] for item in brief["checks"]["left"]] == ["Kenya plans 113 mini-grids [2].", "It is new."]


def test_the_reviewers_source_numbers_follow_the_new_order(answers, draft):
    answers["Draft"] = Draft(**{**draft, "summary": "Kenyan income rose 45.2% [2]."})
    answers["Review"] = Review(doubts=[Doubt(claim=1, wrong_words="Kenyan income", reason="Source 2 says median income.")])
    assert create_brief("Mini-grids")["checks"]["left"][0]["problem"].endswith("Source 1 says median income.")


def test_only_sites_the_user_did_not_name_are_judged(answers):
    create_brief("Mini-grids")
    assert "Vetting" in answers["asked"]
    answers["asked"].clear()
    create_brief("Mini-grids", Options(sites=["energy.go.ke"]))
    assert "Vetting" not in answers["asked"]


def test_a_deep_brief_searches_again_for_what_was_missed(answers):
    create_brief("Mini-grids", Options(depth="deep"))
    assert answers["asked"].count("Plan") == 3  # first round, what was missed, newer news


def test_newer_news_reaches_the_writer_first(answers, monkeypatch, sources):
    def tavily(settings):
        newer = "time_range" in settings
        return {"results": [{"title": "Newest" if newer else "Old", "url": "https://new.com" if newer else "https://old.com",
                             "content": sources[0]["text"] + sources[1]["text"], "score": 0.9}]}

    monkeypatch.setattr(research, "call_tavily", tavily)
    assert [source["title"] for source in create_brief("Mini-grids")["sources"]] == ["Newest", "Old"]


def test_the_brief_goes_ahead_when_the_newer_search_fails(answers, monkeypatch):
    first = research.call_tavily

    def tavily(settings):
        if "time_range" in settings:
            raise BriefError("limit reached")
        return first(settings)

    monkeypatch.setattr(research, "call_tavily", tavily)
    assert create_brief("Mini-grids")["findings"]


def test_advice_for_a_date_that_has_passed_is_sent_back(answers, draft):
    advice = {"action": "Visit a site before April 2020.", "reason": "The study is small."}
    answers["Draft"] = Draft(**{**draft, "recommendations": [advice]})
    left = create_brief("Mini-grids")["checks"]["left"]
    assert [item["problem"] for item in left] == ["Treats April 2020 as still to come, but it has passed."]


def test_problems_the_user_can_fix_are_explained(answers, monkeypatch):
    with pytest.raises(BriefError, match="Enter a topic"):
        create_brief("  ")
    monkeypatch.setattr(research, "call_tavily", lambda settings: {"results": []})
    with pytest.raises(BriefError, match="past year"):
        create_brief("New topic", Options(period="year", refresh=True))
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(BriefError, match="GEMINI_API_KEY"):
        create_brief("Mini-grids")


def test_markdown_and_empty_items_are_cleaned_up(draft):
    draft.update(summary="## **Big** news [Source 1]", gaps=["", "Tariffs"])
    tidied = tidy_draft(draft)
    assert tidied["summary"] == "Big news [1]" and tidied["gaps"] == ["Tariffs"]


def test_follow_up_answers_are_checked_too(answers, brief):
    answers["FollowUp"] = FollowUp(answered=True, text="It connects 70,000 homes [1].")
    assert answer_question("How many homes?", brief)["problems"][0]["problem"] == "The figure 70,000 isn't in the cited source."


def test_website_names_are_cleaned():
    assert clean_sites([" https://www.KNBS.or.ke/reports ", "knbs.or.ke", ""]) == ["knbs.or.ke"]
    with pytest.raises(ValueError, match="doesn't look like a website"):
        clean_sites(["not a site"])
