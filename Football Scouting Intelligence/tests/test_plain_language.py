from types import SimpleNamespace

from app.plain_language import better_than, weaker_than, band, describe, dots, facts, headline, peers_for, rating


def test_bands_turn_percentiles_into_words():
    assert band(93) == "Top 7%"
    assert band(99.6) == "Top 1%"
    assert band(60) == "Above average"
    assert band(50) == "Average"
    assert band(30) == "Below average"
    assert band(5) == "Well below average"
    assert band(None) == "Not enough data"


def test_dots_count_one_per_ten_players_beaten():
    assert dots(93) == 9
    assert dots(100) == 10
    assert dots(0) == 0
    assert dots(None) == 0


def test_headline_names_the_strongest_area_against_peers():
    ratings = [rating("goals_per_90", 93), rating("shots_per_90", 70)]

    assert headline("strikers", "La Liga", ratings) == "Scoring goals: better than 9 in 10 strikers in La Liga."


def test_headline_is_honest_when_nothing_stands_out():
    ratings = [rating("goals_per_90", 40)]

    assert headline("strikers", "La Liga", ratings).startswith("No standout strength yet")


def test_facts_use_counts_from_the_season():
    statistics = SimpleNamespace(position="Striker", matches=31, goals=16, assists=3, shots=73, estimated_minutes=2155)

    assert facts(statistics) == [
        "16 goals and 3 assists in 31 games",
        "Scores every 135 minutes",
        "Takes 3.0 shots a game and scores 22% of them",
    ]


def test_facts_skip_what_a_player_has_not_done():
    statistics = SimpleNamespace(position="Centre Back", matches=20, goals=0, assists=0, shots=None, estimated_minutes=1800)

    assert facts(statistics) == ["0 goals and 0 assists in 20 games"]


def test_describe_returns_headline_facts_and_ratings():
    statistics = SimpleNamespace(position="Striker", matches=10, goals=5, assists=1, shots=20, estimated_minutes=900)

    summary = describe(statistics, "Ligue 1", {"goals_per_90": 80.0}, "strikers")

    assert summary["ratings"][0] == {"metric": "goals_per_90", "label": "Scoring goals", "percentile": 80.0, "band": "Top 20%", "dots": 8}
    assert summary["headline"].endswith("strikers in Ligue 1.")


def test_peers_name_the_positions_a_player_was_ranked_against():
    assert peers_for(("Winger",)) == "wingers"
    assert peers_for(("Striker", "Winger", "Attacking Midfielder")) == "attacking players"
    assert peers_for(("Fullback", "Winger")) == "full-backs and wingers"
    assert peers_for(("Midfielder", "Fullback", "Centre Back")) == "defenders and midfielders"
    assert peers_for(("Attacking Midfielder", "Winger", "Striker", "Midfielder")) == "attackers and midfielders"


def test_facts_use_singular_words_for_one():
    statistics = SimpleNamespace(position="Striker", matches=14, goals=8, assists=1, shots=None, estimated_minutes=1043)

    assert facts(statistics)[0] == "8 goals and 1 assist in 14 games"


def test_comparisons_read_naturally_at_the_extremes():
    assert better_than(100, "strikers") == "better than almost all strikers"
    assert better_than(86, "strikers") == "better than 8 in 10 strikers"
    assert weaker_than(22, "strikers") == "weaker than 7 in 10 strikers"
    assert weaker_than(0, "strikers") == "weaker than almost all strikers"
