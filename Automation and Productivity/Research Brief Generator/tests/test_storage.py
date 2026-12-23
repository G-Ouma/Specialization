import os
from datetime import timedelta

import pytest

from app import storage


@pytest.fixture(params=["sqlite", "postgresql"])
def database(request, monkeypatch):
    """Both databases the app can use. PostgreSQL runs only where TEST_BRIEFS_DATABASE_URL points to an empty test database."""
    if request.param == "postgresql":
        url = os.getenv("TEST_BRIEFS_DATABASE_URL")
        if not url:
            pytest.skip("TEST_BRIEFS_DATABASE_URL is not set")
        monkeypatch.setenv("BRIEFS_DATABASE_URL", url)
        storage.metadata.drop_all(storage.get_engine())
        storage.metadata.create_all(storage.get_engine())
    return storage.get_engine().dialect.name


def test_a_brief_from_start_to_delete(database):
    first, second = storage.add_brief("Wanjikũ's topic", {"depth": "quick"}), storage.add_brief("Second", {})
    storage.set_progress(first, "write", "Reading")
    assert storage.get_brief(first)["step"] == "write"
    storage.finish_brief(first, {"title": "Ngũgĩ"})
    storage.add_question(first, "Why?", {"text": "Because [1].", "answered": True, "problems": []})
    saved = storage.get_brief(first)
    assert (saved["status"], saved["brief"]["title"], saved["options"]["depth"]) == ("ready", "Ngũgĩ", "quick")
    assert saved["questions"][0]["text"] == "Because [1]."
    assert [item["id"] for item in storage.list_briefs()] == [second, first]

    storage.fail_interrupted()
    assert storage.get_brief(second)["status"] == "failed" and storage.get_brief(first)["status"] == "ready"
    assert storage.delete_brief(first) and not storage.delete_brief(first)
    assert storage.get_brief(first) is None


def test_searches_are_replaced_and_expire(database):
    storage.save_search("key", [1])
    storage.save_search("key", [2])
    assert storage.cached_search("key", timedelta(days=1)) == [2]
    assert storage.cached_search("key", timedelta(0)) is None


def test_the_scouting_database_is_never_used(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://scouting")
    assert storage.database_url().startswith("sqlite")
    monkeypatch.setenv("BRIEFS_DATABASE_URL", "postgres://user:pass@host/briefs?sslmode=require")
    assert storage.database_url() == "postgresql+psycopg://user:pass@host/briefs?sslmode=require"
