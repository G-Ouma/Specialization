import csv

from sqlalchemy import text

from alembic import command

from app.database import TEST_DATABASE_URL, TestSessionLocal, alembic_config, test_engine
from app.models import Base, Player, PlayerStatistics
from app.prepare_database import prepare_database
from app.statsbomb import CSV_FIELDS


def write_sample_csv(path):
    row = {field: 0 for field in CSV_FIELDS}
    row.update({
        "player_external_id": "statsbomb-1", "player": "Sample Striker", "nationality": "Kenya",
        "team_external_id": "statsbomb-team-1", "team": "Sample FC",
        "competition": "Sample League", "country": "Kenya", "season": "2015/2016",
        "position": "Striker", "goals": 3, "estimated_minutes": 900,
    })
    with open(path, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerow(row)


def reset_test_database():
    Base.metadata.drop_all(bind=test_engine)
    with test_engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))


def stamp_and_versions():
    with test_engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def test_prepares_a_version_1_database_and_loads_statsbomb_data(tmp_path):
    # A database like the first Render one: version 1.0.0 tables, no migration history, generated players
    reset_test_database()
    command.upgrade(alembic_config(TEST_DATABASE_URL), "0001")
    with test_engine.begin() as connection:
        connection.execute(text("DROP TABLE alembic_version"))
        connection.execute(text("INSERT INTO players (name, position) VALUES ('Generated Player', 'Striker')"))
    data_file = tmp_path / "players.csv"
    write_sample_csv(data_file)

    assert prepare_database(TEST_DATABASE_URL, data_file) is True
    assert stamp_and_versions() == "0005"

    with TestSessionLocal() as session:
        names = [player.name for player in session.query(Player)]
        assert names == ["Sample Striker"]
        assert session.query(PlayerStatistics).count() == 1

    # Running again on the next start changes nothing
    assert prepare_database(TEST_DATABASE_URL, data_file) is False
    with TestSessionLocal() as session:
        assert session.query(Player).count() == 1


def test_builds_an_empty_database_from_the_migrations(tmp_path):
    reset_test_database()
    data_file = tmp_path / "players.csv"
    write_sample_csv(data_file)

    assert prepare_database(TEST_DATABASE_URL, data_file) is True
    assert stamp_and_versions() == "0005"


def test_adds_goalkeeper_statistics_to_data_loaded_before_they_existed(tmp_path):
    reset_test_database()
    data_file = tmp_path / "players.csv"
    write_sample_csv(data_file)
    prepare_database(TEST_DATABASE_URL, data_file)

    # As loaded before goalkeeper statistics: the columns are empty
    with test_engine.begin() as connection:
        connection.execute(text("UPDATE player_statistics SET saves = NULL, save_percentage = NULL"))
        player_id = connection.execute(text("SELECT id FROM players")).scalar()

    assert prepare_database(TEST_DATABASE_URL, data_file) is True

    with TestSessionLocal() as session:
        statistics = session.query(PlayerStatistics).one()
        assert statistics.saves == 0
        # Updated in place, so shortlists and links that use the player keep working
        assert session.query(Player).one().id == player_id

    assert prepare_database(TEST_DATABASE_URL, data_file) is False
