from fastapi.testclient import TestClient

from app.database import TestSessionLocal
from app.main import app, get_session_factory
from app.models import Competition, Player, PlayerStatistics, Season, Team
from app.report import get_scout_report, summary, watch_outs
from app.plain_language import rating

app.dependency_overrides[get_session_factory] = lambda: TestSessionLocal
client = TestClient(app)


def add_striker(name, goals_per_90, aerial, starts=20, games=20):
    with TestSessionLocal() as session:
        league = session.query(Competition).filter_by(name="Report League").first()
        if league is None:
            league = Competition(name="Report League", country="Kenya")
            session.add(league)
        season = session.query(Season).filter_by(name="2025-26").one()
        team = Team(name=f"{name} FC")
        session.add(team)
        session.flush()
        player = Player(name=name, position="Striker")
        session.add(player)
        session.flush()
        session.add(PlayerStatistics(
            player_id=player.id, team_id=team.id, competition_id=league.id, season_id=season.id,
            position="Striker", estimated_minutes=1800, matches=games, estimated_starts=starts,
            goals=round(goals_per_90 * 20), assists=2, shots=40,
            goals_per_90=goals_per_90, shots_per_90=2.0, box_touches_per_90=goals_per_90 * 8,
            aerial_duels_success_rate=aerial,
        ))
        session.commit()


def test_report_ranks_a_player_against_strikers_in_their_league():
    add_striker("Report Finisher", 0.9, 20.0, starts=12, games=20)
    add_striker("Report Target Man", 0.2, 70.0)
    add_striker("Report Squad Player", 0.4, 50.0)

    report = get_scout_report("Report Finisher", session_factory=TestSessionLocal)

    assert report["peer_count"] == 3
    assert report["peers"] == "strikers"
    assert report["strengths"][0] == "Scoring goals: top 1% of strikers."
    assert "Winning headers: bottom 1% of strikers." in report["watch_outs"]
    assert report["watch_outs"][-1] == "Started 12 of 20 games, so check their fitness or role."
    assert report["summary"].startswith("A striker whose biggest strength is scoring goals")


def test_report_endpoint_returns_404_for_an_unknown_player():
    assert client.get("/players/Nobody%20Here/report").status_code == 404
    add_striker("Report Finisher", 0.9, 20.0)
    add_striker("Report Target Man", 0.2, 70.0)
    assert client.get("/players/Report%20Finisher/report").json()["name"] == "Report Finisher"


def test_summary_mentions_a_weak_spot_only_when_there_is_one():
    ratings = [rating("goals_per_90", 90), rating("dribbles_per_90", 60)]

    assert summary("Anyone", "Winger", ratings) == "A winger whose biggest strength is scoring goals (top 10%)."


class Season_:
    estimated_starts = 18
    matches = 20


def test_every_orange_bar_is_a_watch_out():
    # Below average (orange on the report) is always listed; average (grey) never is
    items = watch_outs([rating("blocks_per_90", 34), rating("goals_per_90", 10), rating("shots_per_90", 50)], "centre-backs", Season_())
    assert items == ["Scoring goals: bottom 10% of centre-backs.", "Blocking shots: below average for centre-backs."]


def test_regular_starters_get_no_fitness_warning():
    assert watch_outs([rating("goals_per_90", 50)], "strikers", Season_()) == []


def test_goalkeeper_report_rates_goalkeeping():
    for name, saves, prevented in [("Report Keeper", 80.0, 0.3), ("Other Keeper", 65.0, -0.2), ("Third Keeper", 70.0, 0.0)]:
        with TestSessionLocal() as session:
            league = session.query(Competition).filter_by(name="Test League").one()
            season = session.query(Season).filter_by(name="2025-26").one()
            team = Team(name=f"{name} FC")
            player = Player(name=name, position="Goalkeeper")
            session.add_all([team, player])
            session.flush()
            session.add(PlayerStatistics(
                player_id=player.id, team_id=team.id, competition_id=league.id, season_id=season.id,
                position="Goalkeeper", estimated_minutes=1800, matches=20, estimated_starts=20,
                saves=60, goals_conceded=15, save_percentage=saves, goals_prevented=prevented * 20,
                goals_prevented_per_90=prevented, high_balls_per_90=1.5, sweeper_actions_per_90=0.5,
                pass_accuracy=60.0, passes_complete_per_90=20.0,
            ))
            session.commit()

    report = get_scout_report("Report Keeper", session_factory=TestSessionLocal)

    labels = [item["label"] for item in report["ratings"]]
    assert labels[:4] == ["Keeping goals out", "Stopping shots", "Dealing with crosses", "Sweeping behind the defence"]
    assert report["peers"] == "goalkeepers"
    assert report["strengths"][0] == "Keeping goals out: top 1% of goalkeepers."
