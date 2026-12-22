"""Get a deployed database ready before the app starts.

Render's free plan has no shell, so the start command runs this first:

    python -m app.prepare_database && uvicorn app.main:app --host 0.0.0.0 --port $PORT

It is safe to run on every start:
- a database from version 1.0.0 (tables but no migration history) is marked as the 0001 baseline once
- the migrations bring the schema up to date
- if no StatsBomb players are loaded yet, the StatsBomb data replaces whatever is there
- if the players were loaded before goalkeeper statistics existed, the data is imported again
  (an update in place: player ids stay the same)
- the playing-style model (app/styles.py) is retrained when the data or the model changed
"""
from alembic import command
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.database import DATABASE_URL, alembic_config
from app.import_data import DATA_FILE, import_player_statistics
from app.models import Player, PlayerStatistics, PlayerStyle
from app.styles import MODEL_VERSION, train_styles

BASELINE_REVISION = "0001"


def load_player_data(session_factory, data_file):
    """Import the StatsBomb data if it is missing or out of date. True when anything was imported."""
    with session_factory() as session:
        has_statsbomb_players = session.query(Player).filter(Player.external_id.isnot(None)).first() is not None

    if has_statsbomb_players:
        with session_factory() as session:
            has_keeper_stats = session.query(PlayerStatistics).filter(PlayerStatistics.saves.isnot(None)).first() is not None
        if has_keeper_stats:
            print("Player data already loaded.")
            return False
        print("Goalkeeper statistics missing: updating the StatsBomb data in place.")
        import_player_statistics(data_file, replace=False, session_factory=session_factory)
        return True

    print("No StatsBomb players found: importing the StatsBomb data.")
    import_player_statistics(data_file, replace=True, session_factory=session_factory)
    return True


def refresh_styles(session_factory, force=False):
    """Retrain the playing-style model when the data changed, no styles exist, or the model changed."""
    with session_factory() as session:
        current = session.query(PlayerStyle).filter(PlayerStyle.model_version == MODEL_VERSION).first() is not None
        outdated = session.query(PlayerStyle).filter(PlayerStyle.model_version != MODEL_VERSION).first() is not None
    if current and not outdated and not force:
        print("Playing styles are up to date.")
        return False
    print(f"Playing styles: styled {train_styles(session_factory)} players.")
    return True


def prepare_database(url=None, data_file=DATA_FILE):
    url = url or DATABASE_URL
    engine = create_engine(url)
    config = alembic_config(url)

    try:
        tables = set(inspect(engine).get_table_names())
        if "alembic_version" not in tables and "players" in tables:
            print("Existing version 1.0.0 database found: marking it as the migration baseline.")
            command.stamp(config, BASELINE_REVISION)

        command.upgrade(config, "head")
        print("Database schema is up to date.")

        session_factory = sessionmaker(bind=engine)
        imported = load_player_data(session_factory, data_file)
        refresh_styles(session_factory, force=imported)
        return imported
    finally:
        engine.dispose()


if __name__ == "__main__":
    prepare_database()
