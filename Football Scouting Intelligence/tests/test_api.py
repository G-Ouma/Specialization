from fastapi.testclient import TestClient
from app.main import app
from app.main import get_session_factory
from app.database import TestSessionLocal

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal

client = TestClient(app)

def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Football Scouting Intelligence" in response.text

def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"message": "Football Scouting Intelligence API is running!"}

def test_get_all_players():
    response = client.get("/players")

    assert response.status_code == 200

    players = response.json()

    assert len(players) == 4
    assert players[0]["name"] == "Rashid Moyo"

def test_search_player_by_name():
    response = client.get("/players", params={"name": "Rashid"})

    assert response.status_code == 200

    players = response.json()

    assert len(players) == 1
    assert players[0]["name"] == "Rashid Moyo"


def test_search_players_with_combined_filters():
    response = client.get(
        "/players",
        params={
            "position": "Winger",
            "minimum_goals": 2
        }
    )

    assert response.status_code == 200

    players = response.json()

    assert len(players) == 1

    for player in players:
        assert player["position"] == "Winger"
        assert player["goals"] >= 2

def test_compare_two_players():
    response = client.get(
        "/players/compare",
        params={
            "player1": "Rashid",
            "player2": "George",
            "comparison_type": "cross-position"
        }
    )

    assert response.status_code == 200

    players = response.json()

    assert len(players) == 2
    assert players[0]["name"] == "Rashid Moyo"
    assert players[1]["name"] == "George Kamau"


def test_compare_with_unknown_player():
    response = client.get(
        "/players/compare",
        params={
            "player1": "Unknown Player",
            "player2": "Rashid"
        }
    )

    assert response.status_code == 404


def test_compare_with_ambiguous_player():
    response = client.get(
        "/players/compare",
        params={
            "player1": "Robert",
            "player2": "Rashid"
        }
    )

    assert response.status_code == 400


def test_compare_player_with_themselves():
    response = client.get(
        "/players/compare",
        params={
            "player1": "Rashid",
            "player2": "Rashid Moyo"
        }
    )

    assert response.status_code == 400

def test_player_leaderboard_default():
    response = client.get("/players/leaderboard")

    assert response.status_code == 200

    players = response.json()

    assert len(players) == 4
    assert players[0]["name"] == "Rashid Moyo"
    assert players[0]["value"] == 15


def test_player_leaderboard_with_assists():
    response = client.get(
        "/players/leaderboard",
        params={
            "statistic": "assists",
            "limit": 4
        }
    )

    assert response.status_code == 200

    players = response.json()

    assert len(players) == 4
    assert players[0]["statistic"] == "assists"


def test_leaderboard_rejects_invalid_statistic():
    response = client.get("/players/leaderboard", params={"statistic": "yellow_cards"})

    assert response.status_code == 400


def test_leaderboard_rejects_zero_limit():
    response = client.get("/players/leaderboard", params={"limit": 0})

    assert response.status_code == 422

def test_frontend_files_ask_browsers_to_check_for_updates():
    # After a deploy the browser must not mix an old script with the new page
    for path in ["/", "/shortlist.js", "/coach.js", "/style.css"]:
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-cache"


def test_unchanged_frontend_file_is_a_cheap_304():
    first = client.get("/coach.js")
    again = client.get("/coach.js", headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304


def test_page_links_its_files_with_a_version():
    # Browsers that cached files before the no-cache header still fetch the new ones
    import re
    page = client.get("/").text
    links = re.findall(r'(?:src|href)="([^"#:]+\.(?:js|css)[^"]*)"', page)
    assert links
    assert all("?v=" in link for link in links), links
