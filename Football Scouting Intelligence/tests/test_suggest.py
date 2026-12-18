from fastapi.testclient import TestClient

from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Competition, Player, PlayerStatistics, Season, Team
from app.queries import suggest_players

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def add_player(name, minutes):
    with TestSessionLocal() as session:
        player = Player(name=name, position="Centre Forward")
        session.add(player)
        session.flush()
        session.add(PlayerStatistics(
            player_id=player.id,
            team_id=session.query(Team).first().id,
            competition_id=session.query(Competition).first().id,
            season_id=session.query(Season).first().id,
            position="Centre Forward",
            estimated_minutes=minutes,
        ))
        session.commit()


def test_suggestions_ignore_accents_and_put_name_starts_first():
    add_player("Sergio Agüero", 2500)
    add_player("Agustín Marchesín", 3000)

    names = [row["name"] for row in suggest_players("agu", session_factory=TestSessionLocal)]
    assert names[:2] == ["Agustín Marchesín", "Sergio Agüero"]


def test_suggestions_carry_club_and_league():
    add_player("Jamie Vardy", 3000)

    [row] = suggest_players("vardy", session_factory=TestSessionLocal)
    assert row["position"] == "Centre Forward"
    assert row["team"] and row["competition"] and row["season"]


def test_suggestions_need_two_letters_and_respect_the_limit():
    for index in range(5):
        add_player(f"Test Striker {index}", 100 * index)

    assert suggest_players("t", session_factory=TestSessionLocal) == []
    assert len(suggest_players("test striker", limit=3, session_factory=TestSessionLocal)) == 3


def test_suggest_endpoint():
    add_player("Mesut Özil", 2800)

    response = client.get("/players/suggest", params={"q": "ozil"})
    assert response.status_code == 200
    assert [row["name"] for row in response.json()] == ["Mesut Özil"]

    assert client.get("/players/suggest", params={"q": "ozil", "limit": 50}).status_code == 422
