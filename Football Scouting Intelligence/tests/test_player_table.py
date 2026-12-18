import csv
import io

import pytest
from fastapi.testclient import TestClient

from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Competition, Player, PlayerStatistics, Season, Team
from app.player_table import column_unit, parse_conditions, search_table, table_csv

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def add_player(name, league_name, goals_per_90, aerial, position="Striker", minutes=1800, nationality="Kenya"):
    with TestSessionLocal() as session:
        league = session.query(Competition).filter_by(name=league_name).first()
        if league is None:
            league = Competition(name=league_name, country="Kenya")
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
            position=position, estimated_minutes=minutes, matches=20, goals=round(goals_per_90 * minutes / 90),
            assists=1, chances_created=10, goals_per_90=goals_per_90, aerial_duels_success_rate=aerial,
        ))
        session.commit()


def add_league():
    add_player("Table Finisher", "Table League", 0.9, 20.0)
    add_player("Table Target Man", "Table League", 0.3, 80.0, nationality="Uganda")
    add_player("Table Squad Player", "Table League", 0.5, 50.0)
    add_player("Table Cameo", "Table League", 1.5, 90.0, minutes=200)
    add_player("Other Striker", "Other League", 0.4, 60.0)


def names(result):
    return [row["name"] for row in result["rows"]]


def test_conditions_read_top_percent_and_reject_bad_input():
    assert parse_conditions(["goals_per_90:25"]) == {"goals_per_90": 25.0}
    with pytest.raises(ValueError):
        parse_conditions(["goals:25"])  # a count has no percentile
    with pytest.raises(ValueError):
        parse_conditions(["goals_per_90:lots"])
    assert column_unit("goals_per_90") == "goals per 90"


def test_table_ranks_within_each_league_and_filters_on_top_percent():
    add_league()
    result = search_table(competition="Table League", sort="goals_per_90", session_factory=TestSessionLocal)
    # The cameo is under the default minutes, so neither listed nor counted in percentiles
    assert names(result) == ["Table Finisher", "Table Squad Player", "Table Target Man"]
    assert result["rows"][0]["percentiles"]["goals_per_90"] == 100

    top_scorers = search_table(at_least=["goals_per_90:50"], session_factory=TestSessionLocal)
    assert "Table Finisher" in names(top_scorers)
    assert "Table Target Man" not in names(top_scorers)


def test_table_filters_sorts_and_pages():
    add_league()
    assert names(search_table(name="target", session_factory=TestSessionLocal)) == ["Table Target Man"]
    assert names(search_table(nationality="uganda", session_factory=TestSessionLocal)) == ["Table Target Man"]
    assert "Other Striker" not in names(search_table(exclude_competition="Other League", session_factory=TestSessionLocal))

    by_name = search_table(name="table", sort="name", order="asc", limit=2, offset=1, session_factory=TestSessionLocal)
    assert by_name["total"] == 3
    assert names(by_name) == ["Table Squad Player", "Table Target Man"]

    with_cameo = search_table(minimum_minutes=0, sort="goals_per_90", session_factory=TestSessionLocal)
    assert names(with_cameo)[0] == "Table Cameo"


def test_csv_has_values_and_percentiles():
    add_league()
    text = table_csv(columns=["goals", "goals_per_90"], competition="Table League", session_factory=TestSessionLocal)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0][-3:] == ["Goals", "Scoring goals (goals per 90)", "Scoring goals (percentile)"]
    assert len(rows) == 4


def test_table_endpoints():
    add_league()
    response = client.get("/players/table", params={"top": "goals_per_90:50", "sort": "goals_per_90"})
    assert response.status_code == 200
    assert response.json()["rows"][0]["name"] == "Table Finisher"

    assert client.get("/players/table", params={"sort": "nonsense"}).status_code == 400
    assert client.get("/players/table", params={"top": "goals:10"}).status_code == 400

    download = client.get("/players/table.csv", params={"competition": "Table League"})
    assert download.status_code == 200
    assert download.headers["content-type"].startswith("text/csv")
    assert "attachment" in download.headers["content-disposition"]
