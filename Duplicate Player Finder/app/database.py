"""Database connection and migrations."""

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

PROJECT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_DIR.parent / ".env")

# Its own name, because the shared .env already has a DATABASE_URL for the scouting tool
DATABASE_URL = os.getenv("DUPLICATES_DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("Set DUPLICATES_DATABASE_URL to a PostgreSQL database (see the README)")

# A free online database sleeps when nobody uses it and drops its connections, so check them first
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)


def alembic_config(url=DATABASE_URL):
    config = Config(str(PROJECT_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


def upgrade_database(url=DATABASE_URL):
    """Create the tables, or bring them up to date."""
    command.upgrade(alembic_config(url), "head")


if __name__ == "__main__":
    upgrade_database()
    print("The database is up to date.")
