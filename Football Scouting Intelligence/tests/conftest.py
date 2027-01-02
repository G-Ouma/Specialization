
import pytest

from app.database import TestSessionLocal, create_test_tables
from app.gateway import limits
from app.models import AIAnswer, AIUsage, APILimit, APIRequest, HiddenGem, Player, PlayerStatistics, PlayerStyle, Team, Competition, Season


@pytest.fixture(autouse=True)
def setup_test_database(monkeypatch):
    create_test_tables()
    # The gateway records every request: in tests, never in the real database
    monkeypatch.setattr("app.gateway.record.SessionLocal", TestSessionLocal)
    limits.in_memory.clear()

    with TestSessionLocal() as session:
        # Clear existing test data
        session.query(AIUsage).delete()
        session.query(APIRequest).delete()
        session.query(APILimit).delete()
        session.query(AIAnswer).delete()
        session.query(PlayerStyle).delete()
        session.query(HiddenGem).delete()
        session.query(PlayerStatistics).delete()
        session.query(Player).delete()
        session.query(Team).delete()
        session.query(Competition).delete()
        session.query(Season).delete()

        # Create shared records
        team = Team(name="Test FC")
        competition = Competition(name="Test League")
        season = Season(name="2025-26")

        session.add_all([team, competition, season])
        session.flush()

        # Create sample players
        players_data = [
            ("Rashid Moyo", "Striker", 15, 4),
            ("George Kamau", "Attacking Midfielder", 7, 5),
            ("Robert Mutua", "Midfielder", 3, 3),
            ("Robert Otieno", "Winger", 2, 1),
        ]

        for name, position, goals, assists in players_data:
            player = Player(name=name, position=position)
            session.add(player)
            session.flush()

            statistics = PlayerStatistics(
                player_id=player.id,
                team_id=team.id,
                competition_id=competition.id,
                season_id=season.id,
                position=position,
                goals=goals,
                assists=assists,
                pass_accuracy=80.0,
                interceptions=5,
                tackles_won=3,
                estimated_minutes=900,
                goals_per_90=round(goals / 900 * 90, 2),
                assists_per_90=round(assists / 900 * 90, 2)
            )

            session.add(statistics)

        session.commit()
