import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
TEST_URL = os.getenv("DUPLICATES_TEST_DATABASE_URL")
if not TEST_URL:
    raise RuntimeError("Set DUPLICATES_TEST_DATABASE_URL to an empty PostgreSQL database for the tests")
# The tests delete every table, so refuse anything that is not clearly a test database
if "test" not in make_url(TEST_URL).database:
    raise RuntimeError('The test database needs "test" in its name, because the tests delete everything in it')
os.environ["DUPLICATES_DATABASE_URL"] = TEST_URL

from app.database import upgrade_database  # noqa: E402
from app.main import app  # noqa: E402
from app.sample_data import clear  # noqa: E402
from tests.seasons import Season  # noqa: E402


@pytest.fixture(scope="session")
def engine():
    """A test database built only from the migrations."""
    engine = create_engine(TEST_URL)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    upgrade_database(TEST_URL)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    """A session whose changes are thrown away after the test."""
    with Session(engine) as session:
        yield session
        session.rollback()


@pytest.fixture
def database(engine):
    """The API saves for real, so clear up after each test."""
    yield engine
    with Session(engine) as session, session.begin():
        clear(session)


@pytest.fixture
def client(database):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def season(session):
    return Season(session)


@pytest.fixture
def saved(database):
    """The same season, really saved, for tests that need more than one transaction."""
    with Session(database, expire_on_commit=False) as session, session.begin():
        return Season(session)
