import random

import numpy as np
from fastapi.testclient import TestClient

from app import gems
from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Competition, HiddenGem, Player, PlayerStatistics, Season, Team
from app.scouting import find_candidates

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def add_league(team_count=20, seed=3):
    """Teams from weak to strong, two strikers and three midfielders each. Shooting and scoring follow the team.

    The striker "Gem" plays for a weak team but shoots and scores like one at a mid-table team.
    """
    chance = random.Random(seed)
    with TestSessionLocal() as session:
        league = Competition(name="Gem League", country="Kenya")
        season = session.query(Season).filter_by(name="2025-26").one()
        session.add(league)
        session.flush()
        for number in range(team_count):
            strength = number / (team_count - 1)
            team = Team(name=f"Team {number}")
            session.add(team)
            session.flush()
            for slot, position in enumerate(["Striker", "Striker", "Midfielder", "Midfielder", "Midfielder"]):
                is_gem = number == 2 and slot == 0
                level = 0.75 if is_gem else strength + chance.uniform(-0.1, 0.1)
                shots = max(0.2, 1 + 3 * level)
                goals = 6 if is_gem else round(max(0, 1 + 18 * level)) if position == "Striker" else 1
                player = Player(name="Gem" if is_gem else f"{position} {number}-{slot}", position=position)
                session.add(player)
                session.flush()
                session.add(PlayerStatistics(
                    player_id=player.id, team_id=team.id, competition_id=league.id, season_id=season.id,
                    position=position, estimated_minutes=1800, matches=20, estimated_starts=20,
                    goals=goals, assists=1, shots=round(shots * 20), passes_complete=round(300 + 700 * strength),
                    chances_created=10, goals_per_90=0.05 + 0.6 * level, shots_per_90=shots,
                    box_touches_per_90=1 + 5 * level,
                ))
        session.commit()


def test_finds_the_player_who_beats_a_weak_team():
    add_league()
    assert gems.train_gems(TestSessionLocal) > 0

    with TestSessionLocal() as session:
        rows = {
            name: gem for gem, name in session.query(HiddenGem, Player.name)
            .join(PlayerStatistics, HiddenGem.statistics_id == PlayerStatistics.id)
            .join(Player, PlayerStatistics.player_id == Player.id)
            .filter(HiddenGem.role == "goalscorer")
        }
        assert "Gem" in rows
        assert rows["Gem"].score >= gems.GEM_SCORE
        assert rows["Gem"].reason.startswith("Played for Team 2, one of the lowest-scoring teams in the Gem League. Did more than")
        # Strikers at the strongest teams are not hidden
        assert not {f"Striker {number}-{slot}" for number in range(12, 20) for slot in range(2)} & set(rows)
        first = {name: (gem.score, gem.reason) for name, gem in rows.items()}

    # The same data gives the same gems
    gems.train_gems(TestSessionLocal)
    with TestSessionLocal() as session:
        again = {
            name: (gem.score, gem.reason) for gem, name in session.query(HiddenGem, Player.name)
            .join(PlayerStatistics, HiddenGem.statistics_id == PlayerStatistics.id)
            .join(Player, PlayerStatistics.player_id == Player.id)
            .filter(HiddenGem.role == "goalscorer")
        }
    assert again == first


def test_a_stat_the_team_does_not_explain_is_left_alone():
    values = np.array([1.0, -1.0, 2.0, -2.0])
    assert gems.explained(values, np.zeros(4)) == 0
    assert gems.explained(values, values) == 1
    assert gems.explained(np.zeros(4), np.zeros(4)) == 0

    add_league()
    with TestSessionLocal() as session:
        records = session.query(PlayerStatistics).order_by(PlayerStatistics.id).all()
        strikers = [r for r in records if r.position == "Striker" and r.estimated_minutes == 1800]
        chance = random.Random(1)
        for record in strikers:
            record.aerial_duels_success_rate = chance.uniform(20, 80)
        scored = gems.score_role("target_man", strikers, gems.team_totals(records))
        session.rollback()
    assert scored["stats"]["goals_per_90"]["uses_team"] is True
    assert scored["stats"]["aerial_duels_success_rate"]["uses_team"] is False


def test_search_can_show_only_hidden_gems():
    add_league()
    gems.train_gems(TestSessionLocal)

    everyone = find_candidates("goalscorer", competition="Gem League", limit=100, session_factory=TestSessionLocal)
    marked = {item["name"] for item in everyone["candidates"] if item["hidden_gem"]}
    assert "Gem" in marked and len(marked) < everyone["total"]

    only = client.get("/scouting/search", params={"role": "goalscorer", "hidden_gems": True}).json()
    assert {item["name"] for item in only["candidates"]} == marked
    assert only["total"] == len(marked)
    scores = [item["hidden_gem"]["score"] for item in only["candidates"]]
    assert scores == sorted(scores, reverse=True)


def test_small_or_empty_data_finds_nothing_without_failing():
    assert gems.train_gems(TestSessionLocal) == 0
