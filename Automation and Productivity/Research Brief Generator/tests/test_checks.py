from datetime import date

import pytest

from app.checks import check_text, cited_ids, missing_figures, missing_quotes, passed_date, split_sentences, tidy_citations


@pytest.mark.parametrize("written, expected", [
    ("Up [Source 1].", "Up [1]."),
    ("Up [Source 1, Source 4].", "Up [1, 4]."),
    ("Up [1][3].", "Up [1, 3]."),
    ("Up [1-3].", "Up [1, 2, 3]."),
    ("Up [2; 2].", "Up [2]."),
    ("The [draft] law", "The [draft] law"),
])
def test_citations_are_written_one_way(written, expected):
    assert tidy_citations(written) == expected


def test_sentences_split_around_citations_and_abbreviations():
    text = "Dr. Otieno disagrees [1]. Costs fell 4.5% in 2024. [2] Growth, e.g. In Busia, slowed. It got Kshs. 9 billion.\n\nNew paragraph"
    assert split_sentences(text) == [
        "Dr. Otieno disagrees [1].", "Costs fell 4.5% in 2024. [2]", "Growth, e.g. In Busia, slowed.",
        "It got Kshs. 9 billion.", "New paragraph",
    ]


def test_cited_ids_are_in_order_without_repeats():
    assert cited_ids("A [3, 1]. B [1]. C [2024 report]") == [3, 1]


@pytest.mark.parametrize("sentence, text", [
    ("It costs 1.2 million.", "a cost of 1,200,000"),
    ("It costs 1,200,000.", "a cost of $1.2m"),
    ("About 45% agree.", "45.2 per cent agree"),
    ("Twelve sites, or 12 in all.", "twelve sites"),
    ("It costs KES 9.4 billion.", "a Sh9.4 billion project"),
    ("It costs over Ksh 9.4 billion.", "a KES9.45bn project"),
    ("The mast is 50 m tall.", "a 50-metre mast"),
    ("There are 3 main reasons.", "nothing here"),
    ("COVID-19 hit hard.", "the pandemic"),
])
def test_figures_that_are_in_the_source(sentence, text):
    assert missing_figures(sentence, text) == []


@pytest.mark.parametrize("sentence, text, missing", [
    ("It serves 70,000 homes.", "It serves 60,000 homes.", ["70,000"]),
    ("Exactly 45% agree.", "45.2 per cent agree", ["45%"]),
    ("Around 2019 it began.", "It began in 2018.", ["2019"]),
    ("It costs 1.2 billion.", "It costs 1.2 million.", ["1.2 billion"]),
    ("Prices rose 5%.", "Prices rose.", ["5%"]),
    ("Each pays $9.", "Each pays a fee.", ["9"]),
])
def test_figures_that_are_not_in_the_source(sentence, text, missing):
    assert missing_figures(sentence, text) == missing


def test_quotations_must_match_word_for_word():
    text = "She said: “We can’t work after dark any more.”"
    assert missing_quotes('She said "we can\'t work after dark".', text) == []
    assert missing_quotes('She said "we never work after dark".', text) == ["we never work after dark"]


def test_each_kind_of_problem_is_reported(sources):
    text = "It connects 60,000 homes [1]. It connects 70,000 homes [1]. Everyone likes this source of power. It is new [9]. The sources don't cover tariffs."
    problems = check_text(text, sources, needs_source=True)
    assert [(item["sentence"], item["problem"]) for item in problems] == [
        ("It connects 70,000 homes [1].", "The figure 70,000 isn't in the cited source."),
        ("Everyone likes this source of power.", "No source is given for this."),
        ("It is new [9].", "Cites source 9, which doesn't exist."),
    ]


def test_a_figure_from_a_different_source_is_a_problem(sources):
    assert check_text("Income rose 45.2% [1].", sources, needs_source=True)
    assert not check_text("Income rose 45.2% [2].", sources, needs_source=True)


@pytest.mark.parametrize("sentence, problem", [
    ("Income is projected to rise 45.2% [2].", True),
    ("Fact.MR projects that income will rise 45.2% [2].", False),
    ("Income is expected to rise 45.2%, according to one study [2].", False),
    ("According to one study, income has an estimated rise of 45.2% [2].", False),
    ("Income is expected to rise [2].", False),
    ("Income rose 45.2% [2].", False),
])
def test_forecasts_must_say_who_made_them(sources, sentence, problem):
    assert bool(check_text(sentence, sources, needs_source=True)) == problem


@pytest.mark.parametrize("text, heading, passed", [
    ("Audit your apps before April 2026.", False, "April 2026"), ("Move by 14 April 2026.", False, "14 April 2026"),
    ("Plan past the April 2026 sunset.", False, "April 2026"), ("Finish by December 2026.", False, ""), ("Finish by December 23, 2026.", False, "December 23, 2026"),
    ("Finish by October 2029.", False, ""), ("Support ended in April 2026.", False, ""),
    ("Support will end in April 2026", True, "April 2026"), ("Support ended in April 2026", True, ""),
])
def test_dates_that_have_passed_are_not_ahead(text, heading, passed):
    assert passed_date(text, date(2026, 12, 24), heading) == passed


def test_a_missing_version_number_is_shown_with_its_name():
    assert missing_figures("It runs on Windows 11 today.", "It runs on Windows 10.") == ["Windows 11"]
    assert missing_figures("It opened on April 14 and served 60 homes.", "Nothing.") == ["14", "60"]


def test_judgement_needs_no_source_but_its_figures_are_still_checked(sources):
    assert not check_text("This looks promising.", sources, needs_source=False)
    assert check_text("This could reach 99,000 homes.", sources, needs_source=False)
    assert not check_text("This could reach 99,000 homes.", sources, needs_source=False, topic="Reaching 99,000 homes")
