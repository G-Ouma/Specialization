from fastapi.testclient import TestClient

from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Player, PlayerStatistics, Team, Competition, Season
from app.queries import search_players, count_players, get_player_leaderboard, calculate_player_percentiles, get_player_profile, get_competitions

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def add_english_league():
    """A second league with two strikers who score far more often than the Test League's."""
    with TestSessionLocal() as session:
        league = Competition(name="Premier League", country="England")
        season = Season(name="2015-16")
        team = Team(name="London FC", external_id="statsbomb:20")
        session.add_all([league, season, team])
        session.flush()

        for name, goals in (("Eddie England", 30), ("Frank Forward", 20)):
            player = Player(name=name, position="Striker", external_id=f"test:{name}")
            session.add(player)
            session.flush()
            session.add(PlayerStatistics(
                player_id=player.id, team_id=team.id, competition_id=league.id, season_id=season.id,
                position="Striker", goals=goals, goals_per_90=round(goals / 900 * 90, 2), estimated_minutes=900,
            ))
        session.commit()


def test_search_filters_by_competition_and_season():
    add_english_league()

    results = search_players(competition="Premier League", season="2015-16", session_factory=TestSessionLocal)

    assert [player.name for player, *_ in results] == ["Eddie England", "Frank Forward"]
    assert count_players(competition="Premier League", session_factory=TestSessionLocal) == 2
    assert count_players(competition="Test League", session_factory=TestSessionLocal) == 4


def test_players_endpoint_shows_team_and_league():
    add_english_league()

    [player] = client.get("/players", params={"name": "Eddie"}).json()

    assert player["team"] == "London FC"
    assert player["competition"] == "Premier League"
    assert player["country"] == "England"
    assert player["season"] == "2015-16"


def test_competitions_list_has_both_leagues():
    add_english_league()

    leagues = {(item["competition"], item["season"]): item["players"] for item in get_competitions(session_factory=TestSessionLocal)}

    assert leagues == {("Premier League", "2015-16"): 2, ("Test League", "2025-26"): 4}
    assert client.get("/competitions").status_code == 200


def test_leaderboard_filters_by_competition():
    add_english_league()

    results = get_player_leaderboard(statistic="goals", competition="Test League", session_factory=TestSessionLocal)
    names = [player.name for player, *_ in results]

    assert "Eddie England" not in names
    assert names[0] == "Rashid Moyo"


def test_leaderboard_endpoint_shows_league():
    add_english_league()

    top = client.get("/players/leaderboard", params={"statistic": "goals", "limit": 1}).json()[0]

    assert top["name"] == "Eddie England"
    assert top["competition"] == "Premier League"


def test_percentiles_compare_within_the_players_own_league():
    add_english_league()

    with TestSessionLocal() as session:
        rashid = session.query(Player).filter_by(name="Rashid Moyo").one()
        eddie = session.query(Player).filter_by(name="Eddie England").one()
        frank = session.query(Player).filter_by(name="Frank Forward").one()

        # Rashid is the only Test League striker, so the higher-scoring English strikers are not his peers
        assert calculate_player_percentiles(session, rashid)["goals_per_90"] is None
        assert calculate_player_percentiles(session, eddie)["goals_per_90"] == 100
        assert calculate_player_percentiles(session, frank)["goals_per_90"] == 0


def test_percentiles_across_leagues_when_a_season_is_chosen():
    add_english_league()

    with TestSessionLocal() as session:
        rashid = session.query(Player).filter_by(name="Rashid Moyo").one()
        percentiles = calculate_player_percentiles(session, rashid, season="2025-26")

    # Only the Test League has a 2025-26 season, so Rashid has no peers to rank against
    assert percentiles["goals_per_90"] is None


def test_profile_uses_the_record_with_most_minutes():
    with TestSessionLocal() as session:
        rashid = session.query(Player).filter_by(name="Rashid Moyo").one()
        league = Competition(name="Cup", country="Kenya")
        team = Team(name="Loan FC")
        season = session.query(Season).one()
        session.add_all([league, team])
        session.flush()
        session.add(PlayerStatistics(player_id=rashid.id, team_id=team.id, competition_id=league.id, season_id=season.id, position="Striker", goals=1, estimated_minutes=90))
        session.commit()

    profile = get_player_profile("Rashid Moyo", session_factory=TestSessionLocal)

    assert profile["team"] == "Test FC"
    assert profile["competition"] == "Test League"


def test_dashboard_counts_leagues():
    add_english_league()

    assert client.get("/dashboard").json()["total_competitions"] == 2
