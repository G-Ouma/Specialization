import random

import numpy as np
from fastapi.testclient import TestClient

from app import styles
from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Competition, Player, PlayerStatistics, PlayerStyle, Season, Team
from app.report import get_scout_report
from app.scouting import find_candidates

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal


def add_strikers(count, league_name="Style League", seed=1):
    """Strikers of two clear kinds: aerial target men and dribbling inside forwards."""
    rng = random.Random(seed)
    with TestSessionLocal() as session:
        league = Competition(name=league_name, country="Kenya")
        season = session.query(Season).filter_by(name="2025-26").one()
        session.add(league)
        session.flush()
        for index in range(count):
            target_man = index % 2 == 0
            team = Team(name=f"{league_name} {index} FC")
            player = Player(name=f"{'Header' if target_man else 'Dribbler'} {league_name} {index}", position="Striker")
            session.add_all([team, player])
            session.flush()
            session.add(PlayerStatistics(
                player_id=player.id, team_id=team.id, competition_id=league.id, season_id=season.id,
                position="Striker", estimated_minutes=1800, matches=20, estimated_starts=20, goals=8, assists=3,
                aerial_duels_success_rate=(70 if target_man else 25) + rng.random() * 10,
                box_touches_per_90=(6 if target_man else 3) + rng.random(),
                goals_per_90=0.4 + rng.random() * 0.1,
                dribbles_per_90=(0.5 if target_man else 3.5) + rng.random() * 0.3,
                shots_per_90=(2.0 if target_man else 3.0) + rng.random() * 0.3,
                assists_per_90=(0.05 if target_man else 0.3) + rng.random() * 0.05,
            ))
        session.commit()


def test_every_style_has_a_name_description_and_valid_prototype():
    for group in styles.GROUPS.values():
        assert group["styles"]
        for key, (label, about, weights) in group["styles"].items():
            assert label and about.endswith(".")
            assert set(weights) <= set(group["stats"]), key
            assert all(0 <= value <= 100 for value in weights.values())
    assert styles.group_for("Winger") == "attackers"
    assert styles.group_for("Goalkeeper") == "goalkeepers"
    assert styles.group_for("Coach") is None


def test_training_separates_playing_styles_and_is_repeatable():
    add_strikers(40)
    first = styles.train_styles(TestSessionLocal)
    with TestSessionLocal() as session:
        rows = {row.statistics_id: row.style for row in session.query(PlayerStyle)}
        names = dict(session.query(PlayerStatistics.id, Player.name).join(Player, Player.id == PlayerStatistics.player_id))
    assert first >= 40
    headers = [rows[i] for i, name in names.items() if name.startswith("Header") and i in rows]
    dribblers = [rows[i] for i, name in names.items() if name.startswith("Dribbler") and i in rows]
    # Six attacking styles on two kinds of player: the aerial ones mostly land on Target man, the dribblers never do
    assert headers.count("target_man") > len(headers) / 2
    assert "target_man" not in dribblers

    styles.train_styles(TestSessionLocal)
    with TestSessionLocal() as session:
        assert {row.statistics_id: row.style for row in session.query(PlayerStyle)} == rows


def test_few_players_fall_back_to_the_prototypes():
    group = styles.GROUPS["goalkeepers"]
    matrix = np.full((2, len(group["stats"])), 50.0)
    assert np.array_equal(styles.fit_group(group, matrix), styles.prototypes(group))


def test_players_without_enough_minutes_get_no_style():
    add_strikers(10)
    with TestSessionLocal() as session:
        stats = session.query(PlayerStatistics).first()
        stats.estimated_minutes = 300
        stats_id = stats.id
        session.commit()
    styles.train_styles(TestSessionLocal)
    with TestSessionLocal() as session:
        assert session.query(PlayerStyle).filter_by(statistics_id=stats_id).first() is None


def test_style_shows_on_the_report_search_and_api():
    add_strikers(30)
    styles.train_styles(TestSessionLocal)

    report = get_scout_report("Header Style League 0", session_factory=TestSessionLocal)
    assert report["style"]["key"] == "target_man"
    assert report["style"]["label"] == "Target man"
    assert len(report["style"]["defined_by"]) == styles.DEFINING_STATS
    assert 0 <= report["style"]["match"] <= 100

    found = find_candidates("target_man", competition="Style League", session_factory=TestSessionLocal)
    assert all("style" in item for item in found["candidates"])
    assert any(item["style"] and item["style"]["key"] == "target_man" for item in found["candidates"])
    assert all("statistics_id" not in item for item in found["candidates"])

    response = TestClient(app).get("/players/Header Style League 0/report")
    assert response.json()["style"]["label"] == "Target man"


def test_report_without_a_trained_style_says_none():
    add_strikers(4)
    assert get_scout_report("Header Style League 0", session_factory=TestSessionLocal)["style"] is None


def test_table_filters_by_style_and_rejects_unknown_ones():
    add_strikers(30)
    styles.train_styles(TestSessionLocal)
    http = TestClient(app)

    table = http.get("/players/table", params={"style": "target_man"}).json()
    assert table["total"] > 0
    assert {row["style"]["key"] for row in table["rows"]} == {"target_man"}
    assert "Playing style" in http.get("/players/table.csv", params={"style": "target_man"}).text.splitlines()[0]
    assert http.get("/players/table", params={"style": "nonsense"}).status_code == 400

    listed = http.get("/styles").json()
    assert {item["key"] for item in listed} == set(styles.STYLES)


def test_match_score_runs_from_a_mix_to_a_clear_example():
    assert styles.match_score(np.array([10.0, 10.0, 30.0])) == 0
    assert styles.match_score(np.array([40.0, 10.0, 20.0])) == 100
