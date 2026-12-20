from fastapi.testclient import TestClient

from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Competition, Player, PlayerStatistics, Season, Team
from app.similarity import explain, find_similar_players, similarity

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def add_player(name, league_name, scoring, heading, position="Striker", team_name=None, minutes=1800):
    """scoring and heading run 0 to 1; a high scorer has high goals, shots and box touches."""
    with TestSessionLocal() as session:
        league = session.query(Competition).filter_by(name=league_name).first()
        if league is None:
            league = Competition(name=league_name, country="Kenya")
            session.add(league)
        season = session.query(Season).filter_by(name="2025-26").one()
        team = session.query(Team).filter_by(name=team_name or f"{name} FC").first()
        if team is None:
            team = Team(name=team_name or f"{name} FC")
            session.add(team)
        session.flush()
        player = Player(name=name, position=position)
        session.add(player)
        session.flush()
        session.add(PlayerStatistics(
            player_id=player.id, team_id=team.id, competition_id=league.id, season_id=season.id,
            position=position, estimated_minutes=minutes, matches=20, estimated_starts=20,
            goals=round(scoring * 20), assists=1, shots=40, chances_created=5,
            goals_per_90=scoring, shots_per_90=scoring * 4, box_touches_per_90=scoring * 8,
            assists_per_90=0.1, dribbles_per_90=1.0, ball_won_opponent_per_90=0.5,
            aerial_duels_success_rate=heading * 100,
        ))
        session.commit()


def add_two_leagues():
    add_player("Home Finisher", "Home League", 0.9, 0.2)
    add_player("Home Target Man", "Home League", 0.2, 0.9)
    add_player("Home Squad Player", "Home League", 0.5, 0.5)
    add_player("Away Finisher", "Away League", 0.6, 0.1)
    add_player("Away Target Man", "Away League", 0.1, 0.8)
    add_player("Away Squad Player", "Away League", 0.3, 0.4)


def test_similarity_is_100_for_identical_profiles_and_needs_shared_metrics():
    profile = {"a": 90, "b": 10, "c": 50}
    assert similarity(profile, dict(profile)) == 100
    assert similarity(profile, {"a": 80, "b": 20, "c": 40}) == 90
    assert similarity(profile, {"a": 90, "b": None, "c": None}) is None


def test_explain_names_shared_strengths_and_the_biggest_difference():
    reason, difference = explain(
        "Home Finisher",
        {"goals_per_90": 95, "aerial_duels_success_rate": 10},
        {"goals_per_90": 85, "aerial_duels_success_rate": 60},
    )
    assert reason == "Like Home Finisher, strong at scoring goals."
    assert difference == "Better at winning headers (above average, where Home Finisher is well below average)."


def test_the_closest_style_comes_first_even_from_another_league():
    add_two_leagues()

    result = find_similar_players("Home Finisher", session_factory=TestSessionLocal)
    names = [match["name"] for match in result["matches"]]

    # Away Finisher scores fewer goals in absolute terms, but tops his own league like Home Finisher does
    assert names[0] == "Away Finisher"
    assert names.index("Away Finisher") < names.index("Away Target Man")
    assert "Home Finisher" not in names
    assert result["matches"][0]["reason"].startswith("Like Home Finisher")
    assert result["player"]["position"] == "Striker"


def test_filters_leave_out_team_mates_leagues_and_short_spells():
    add_two_leagues()
    add_player("Home Team Mate", "Home League", 0.9, 0.2, team_name="Home Finisher FC")
    add_player("Away Cameo", "Away League", 0.7, 0.1, minutes=300)

    names = [m["name"] for m in find_similar_players("Home Finisher", session_factory=TestSessionLocal)["matches"]]
    assert "Home Team Mate" not in names
    assert "Away Cameo" not in names

    with_mates = find_similar_players("Home Finisher", include_same_team=True, session_factory=TestSessionLocal)
    assert "Home Team Mate" in [m["name"] for m in with_mates["matches"]]

    away_only = find_similar_players("Home Finisher", exclude_competition="Home League", session_factory=TestSessionLocal)
    assert {m["competition"] for m in away_only["matches"]} == {"Away League"}


def test_similar_endpoint():
    add_two_leagues()
    response = client.get("/players/Home%20Finisher/similar", params={"limit": 2})
    assert response.status_code == 200
    assert len(response.json()["matches"]) == 2

    assert client.get("/players/Nobody%20Here/similar").status_code == 404

    # Goalkeepers are compared only with other goalkeepers
    add_player("Home Keeper", "Home League", 0.0, 0.5, position="Goalkeeper")
    add_player("Away Keeper", "Home League", 0.0, 0.5, position="Goalkeeper")
    response = client.get("/players/Home%20Keeper/similar")
    assert response.status_code == 200
    matches = response.json()["matches"]
    assert {match["position"] for match in matches} <= {"Goalkeeper"}
    assert all("let in over" in match["record"] for match in matches)
