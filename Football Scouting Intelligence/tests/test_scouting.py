import pytest
from fastapi.testclient import TestClient

from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Player, PlayerStatistics, Team, Competition, Season
from app.scouting import find_candidates, list_roles

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def add_forward(name, league_name, country, goals_per_90, minutes=1800, nationality="Kenya", position="Striker"):
    with TestSessionLocal() as session:
        league = session.query(Competition).filter_by(name=league_name, country=country).first()
        if league is None:
            league = Competition(name=league_name, country=country)
            session.add(league)
        season = session.query(Season).filter_by(name="2025-26").one()
        team = Team(name=f"{name} FC")
        session.add(team)
        session.flush()

        player = Player(name=name, position=position, nationality=nationality)
        session.add(player)
        session.flush()
        session.add(PlayerStatistics(
            player_id=player.id, team_id=team.id, competition_id=league.id, season_id=season.id,
            position=position, estimated_minutes=minutes,
            goals_per_90=goals_per_90, shots_per_90=goals_per_90 * 4, box_touches_per_90=goals_per_90 * 8,
        ))
        session.commit()


def names(result):
    return [candidate["name"] for candidate in result["candidates"]]


def test_roles_are_listed():
    roles = {role["role"] for role in list_roles()}

    assert {"goalscorer", "creator", "ball_winner", "centre_back", "progressor", "crosser", "tackler", "target_man", "ball_keeper", "goalkeeper"} <= roles
    assert client.get("/scouting/roles").status_code == 200


def test_goalscorers_rank_by_scoring_within_their_league():
    add_forward("Top Scorer", "Super League", "Kenya", 0.9)
    add_forward("Average Scorer", "Super League", "Kenya", 0.4)
    add_forward("Low Scorer", "Super League", "Kenya", 0.1)

    result = find_candidates("goalscorer", competition="Super League", session_factory=TestSessionLocal)

    assert names(result) == ["Top Scorer", "Average Scorer", "Low Scorer"]
    assert result["candidates"][0]["score"] == 100
    assert result["candidates"][-1]["score"] == 0

    # total counts every match, so the page can say "top 2 of 3"
    top_two = find_candidates("goalscorer", competition="Super League", limit=2, session_factory=TestSessionLocal)
    assert len(top_two["candidates"]) == 2
    assert top_two["total"] == 3


def test_best_player_in_a_weaker_league_scores_as_high_as_in_a_stronger_one():
    add_forward("Kenyan Star", "Super League", "Kenya", 0.6)
    add_forward("Kenyan Backup", "Super League", "Kenya", 0.2)
    add_forward("English Star", "Premier League", "England", 0.9)
    add_forward("English Backup", "Premier League", "England", 0.5)

    scores = {c["name"]: c["score"] for c in find_candidates("goalscorer", session_factory=TestSessionLocal)["candidates"]}

    assert scores["Kenyan Star"] == scores["English Star"] == 100


def test_exclude_a_league_and_filter_by_nationality():
    add_forward("Kenyan Star", "Super League", "Kenya", 0.6)
    add_forward("Kenyan Backup", "Super League", "Kenya", 0.2)
    add_forward("Ugandan Star", "Premier League", "Uganda", 0.7, nationality="Uganda")
    add_forward("Ugandan Backup", "Premier League", "Uganda", 0.3, nationality="Uganda")

    # 1,000 minutes leaves out the shared fixture's 900-minute Test League players
    outside_kenya = find_candidates("goalscorer", exclude_competition="Super League", minimum_minutes=1000, session_factory=TestSessionLocal)
    kenyans = find_candidates("goalscorer", nationality="kenya", session_factory=TestSessionLocal)

    assert names(outside_kenya) == ["Ugandan Star", "Ugandan Backup"]
    assert names(kenyans) == ["Kenyan Star", "Kenyan Backup"]


def test_players_under_the_minutes_floor_are_left_out():
    add_forward("Regular", "Super League", "Kenya", 0.5)
    add_forward("Cameo", "Super League", "Kenya", 3.0, minutes=200)

    assert "Cameo" not in names(find_candidates("goalscorer", session_factory=TestSessionLocal))
    assert "Cameo" in names(find_candidates("goalscorer", minimum_minutes=100, session_factory=TestSessionLocal))


def test_role_positions_are_respected():
    add_forward("Scoring Defender", "Super League", "Kenya", 0.9, position="Centre Back")
    add_forward("Striker One", "Super League", "Kenya", 0.3)

    assert "Scoring Defender" not in names(find_candidates("goalscorer", session_factory=TestSessionLocal))


def test_unknown_role_is_rejected():
    with pytest.raises(ValueError):
        find_candidates("libero", session_factory=TestSessionLocal)

    assert client.get("/scouting/search", params={"role": "libero"}).status_code == 400


def test_search_endpoint_returns_candidates_with_league():
    add_forward("Kenyan Star", "Super League", "Kenya", 0.6)
    add_forward("Kenyan Backup", "Super League", "Kenya", 0.2)

    data = client.get("/scouting/search", params={"role": "goalscorer"}).json()

    assert data["label"] == "Goal-scoring forward"
    assert data["candidates"][0]["competition"] == "Super League"
    assert set(data["candidates"][0]["metrics"]) == {"goals_per_90", "shots_per_90", "box_touches_per_90"}


def test_candidates_come_with_a_plain_language_summary():
    add_forward("Clear Finisher", "Super League", "Kenya", 0.9)
    add_forward("Squad Forward", "Super League", "Kenya", 0.3)

    top = find_candidates("goalscorer", competition="Super League", session_factory=TestSessionLocal)["candidates"][0]

    assert top["headline"] == "Scoring goals: better than almost all attacking players in Super League."
    assert [item["label"] for item in top["ratings"]] == ["Scoring goals", "Shooting", "Getting into the box"]
    assert top["ratings"][0]["dots"] == 10


def test_a_position_narrows_the_role_pool():
    add_forward("Wide Man", "Super League", "Kenya", 0.5, position="Winger")
    add_forward("Other Winger", "Super League", "Kenya", 0.2, position="Winger")
    add_forward("Number Nine", "Super League", "Kenya", 0.5)

    result = find_candidates("goalscorer", competition="Super League", position="Winger", session_factory=TestSessionLocal)

    assert names(result) == ["Wide Man", "Other Winger"]
    response = client.get("/scouting/search", params={"role": "goalscorer", "position": "Centre Back"})
    assert response.status_code == 400


def add_keeper(name, save_percentage, goals_prevented_per_90, high_balls=1.5, sweeping=0.8):
    add_forward(name, "Keeper League", "Kenya", 0.0, position="Goalkeeper")
    with TestSessionLocal() as session:
        stats = session.query(PlayerStatistics).join(Player).filter(Player.name == name).one()
        stats.matches, stats.saves, stats.goals_conceded = 20, 60, 20
        stats.save_percentage = save_percentage
        stats.goals_prevented = goals_prevented_per_90 * 20
        stats.goals_prevented_per_90 = goals_prevented_per_90
        stats.high_balls_per_90 = high_balls
        stats.sweeper_actions_per_90 = sweeping
        session.commit()


def test_goalkeepers_rank_on_shot_stopping_and_command_of_the_box():
    add_keeper("Wall Keeper", 78.0, 0.25)
    add_keeper("Leaky Keeper", 62.0, -0.30)
    add_keeper("Average Keeper", 70.0, 0.0)

    result = find_candidates("goalkeeper", session_factory=TestSessionLocal)

    assert names(result) == ["Wall Keeper", "Average Keeper", "Leaky Keeper"]
    best = result["candidates"][0]
    assert best["headline"].startswith("Keeping goals out: better than")
    assert best["headline"].endswith("goalkeepers in Keeper League.")
    assert best["facts"][0] == "60 saves and 20 goals let in over 20 games"
    assert "Kept out about 5 goals more than an average keeper would" in best["facts"]
    assert names(find_candidates("goalkeeper", position="Goalkeeper", session_factory=TestSessionLocal))[0] == "Wall Keeper"
