from fastapi.testclient import TestClient

from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Player, PlayerStatistics, Team, Competition, Season
from app.queries import count_players, search_players, get_player_leaderboard, get_player_profile, calculate_player_percentiles, DEFAULT_MINIMUM_MINUTES

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def add_player(name, position, minutes, **values):
    with TestSessionLocal() as session:
        team = session.query(Team).first()
        competition = session.query(Competition).first()
        season = session.query(Season).first()
        player = Player(name=name, position=position)
        session.add(player)
        session.flush()
        session.add(PlayerStatistics(player_id=player.id, team_id=team.id, competition_id=competition.id, season_id=season.id, position=position, estimated_minutes=minutes, **values))
        session.commit()


def test_count_matches_search_for_position():
    # "Midfielder" must not also count the Attacking Midfielder
    total = count_players(position="Midfielder", session_factory=TestSessionLocal)
    results = search_players(position="Midfielder", session_factory=TestSessionLocal)

    assert total == len(results) == 1


def test_count_endpoint_matches_players_endpoint():
    count = client.get("/players/count", params={"position": "Midfielder"}).json()["total"]
    players = client.get("/players", params={"position": "Midfielder"}).json()

    assert count == len(players) == 1


def test_rate_leaderboard_excludes_low_minute_players():
    add_player("Cameo Sub", "Striker", 20, goals=1, goals_per_90=4.5)

    results = get_player_leaderboard(statistic="goals_per_90", session_factory=TestSessionLocal)

    assert "Cameo Sub" not in [player.name for player, *_ in results]
    assert results[0][0].name == "Rashid Moyo"


def test_rate_leaderboard_minimum_can_be_lowered():
    add_player("Cameo Sub", "Striker", 20, goals=1, goals_per_90=4.5)

    results = get_player_leaderboard(statistic="goals_per_90", minimum_minutes=0, session_factory=TestSessionLocal)

    assert results[0][0].name == "Cameo Sub"


def test_total_leaderboard_keeps_low_minute_players():
    add_player("Cameo Sub", "Striker", 20, goals=1)

    results = get_player_leaderboard(statistic="goals", session_factory=TestSessionLocal)

    assert "Cameo Sub" in [player.name for player, *_ in results]


def test_leaderboard_filters_by_position():
    response = client.get("/players/leaderboard", params={"statistic": "goals", "position": "Winger"})

    assert response.status_code == 200
    assert [player["name"] for player in response.json()] == ["Robert Otieno"]
    assert response.json()[0]["minutes"] == 900


def test_percentiles_ignore_low_minute_peers():
    add_player("Striker Two", "Striker", 900, goals=5, goals_per_90=0.5)
    add_player("Cameo Sub", "Striker", 20, goals=1, goals_per_90=4.5)

    with TestSessionLocal() as session:
        player = session.query(Player).filter_by(name="Rashid Moyo").one()
        percentiles = calculate_player_percentiles(session, player)

    # Top of the two qualified strikers; the 20-minute cameo does not count
    assert percentiles["goals_per_90"] == 100


def test_percentiles_include_an_unqualified_player_themself():
    add_player("Cameo Sub", "Striker", 20, goals=1, goals_per_90=4.5)

    with TestSessionLocal() as session:
        player = session.query(Player).filter_by(name="Cameo Sub").one()
        percentiles = calculate_player_percentiles(session, player)

    assert percentiles["goals_per_90"] == 100


def test_profile_ranks_use_per_90_values():
    # Fewer goals in far fewer minutes: the better scoring rate should rank first
    add_player("Super Sub", "Striker", 450, goals=10, goals_per_90=2.0)

    profile = get_player_profile("Super Sub", session_factory=TestSessionLocal)
    ranking = profile["positional_ranking"]

    assert ranking["goals_rank"] == 1
    assert ranking["goals_total"] == 2
    assert ranking["qualified"] is True


def test_profile_ranks_leave_out_missing_values():
    add_player("Striker Two", "Striker", 900, goals=5, goals_per_90=0.5, pass_accuracy=None)

    profile = get_player_profile("Striker Two", session_factory=TestSessionLocal)
    ranking = profile["positional_ranking"]

    assert ranking["passing_accuracy_rank"] is None
    assert ranking["passing_accuracy_total"] == 1
    assert ranking["goals_rank"] == 2


def test_profile_flags_low_minutes_and_excludes_cameo_peers():
    add_player("Cameo Sub", "Striker", 20, goals=1, goals_per_90=4.5)

    cameo = get_player_profile("Cameo Sub", session_factory=TestSessionLocal)["positional_ranking"]
    rashid = get_player_profile("Rashid Moyo", session_factory=TestSessionLocal)["positional_ranking"]

    assert cameo["qualified"] is False
    assert cameo["minimum_minutes"] == DEFAULT_MINIMUM_MINUTES
    assert rashid["goals_rank"] == 1
    assert rashid["goals_total"] == 1


def test_profile_adds_computed_per_90_figures():
    add_player("Creator", "Striker", 900, chances_created=20, aerial_duels_won=10)

    statistics = get_player_profile("Creator", session_factory=TestSessionLocal)["statistics"]

    assert statistics["chances_created_per_90"] == 2.0
    assert statistics["aerial_duels_won_per_90"] == 1.0


def test_profile_endpoint_uses_test_database():
    response = client.get("/players/Rashid Moyo/profile")

    assert response.status_code == 200
    assert response.json()["team"] == "Test FC"


def test_compare_flags_minutes_qualification():
    add_player("Cameo Sub", "Striker", 20, goals=1, goals_per_90=4.5)

    response = client.get("/players/compare", params={"player1": "Rashid", "player2": "Cameo"})

    assert response.status_code == 200
    data = {player["name"]: player for player in response.json()}
    assert data["Rashid Moyo"]["minutes_qualified"] is True
    assert data["Cameo Sub"]["minutes_qualified"] is False
