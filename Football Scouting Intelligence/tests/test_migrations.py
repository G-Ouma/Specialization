from sqlalchemy import inspect, text

from app.database import TEST_DATABASE_URL, upgrade_database, test_engine
from app.models import Base


def test_migrations_build_the_current_schema():
    # Start from an empty test database and build it only from the migrations
    Base.metadata.drop_all(bind=test_engine)
    with test_engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))

    upgrade_database(TEST_DATABASE_URL)

    inspector = inspect(test_engine)
    player_columns = {column["name"] for column in inspector.get_columns("players")}
    statistics_columns = {column["name"] for column in inspector.get_columns("player_statistics")}
    competition_columns = {column["name"] for column in inspector.get_columns("competitions")}

    assert {"external_id", "nationality", "position"} <= player_columns
    assert "position" in statistics_columns
    assert "ai_usage" in inspector.get_table_names()
    assert "player_styles" in inspector.get_table_names()
    assert "hidden_gems" in inspector.get_table_names()
    assert "ai_answers" in inspector.get_table_names()
    assert "api_requests" in inspector.get_table_names()
    assert "api_limits" in inspector.get_table_names()
    assert {"saves", "goals_conceded", "save_percentage", "goals_prevented_per_90", "high_balls_per_90", "sweeper_actions_per_90"} <= statistics_columns
    assert "country" in competition_columns

    with test_engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0010"
