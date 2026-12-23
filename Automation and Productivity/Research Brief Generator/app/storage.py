"""Saved briefs and cached searches, in one small SQLite file."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS briefs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    options TEXT NOT NULL,
    status TEXT NOT NULL,
    step TEXT NOT NULL DEFAULT '',
    detail TEXT NOT NULL DEFAULT '',
    error TEXT NOT NULL DEFAULT '',
    brief TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brief_id INTEGER NOT NULL REFERENCES briefs(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS searches (
    key TEXT PRIMARY KEY,
    results TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now() -> datetime:
    return datetime.now(timezone.utc)


@contextmanager
def connect():
    """A connection that commits when the block ends, rolls back on an error, and always closes."""
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(config.DATA_DIR / "briefs.db", timeout=30)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA)
        with connection:
            yield connection
    finally:
        connection.close()


# ---------- Briefs ----------

def add_brief(topic: str, options: dict) -> int:
    with connect() as db:
        return db.execute(
            "INSERT INTO briefs (topic, options, status, created_at) VALUES (?, ?, 'working', ?)",
            (topic, json.dumps(options), now().isoformat()),
        ).lastrowid


def set_progress(brief_id: int, step: str, detail: str) -> None:
    with connect() as db:
        db.execute("UPDATE briefs SET step = ?, detail = ? WHERE id = ?", (step, detail, brief_id))


def finish_brief(brief_id: int, brief: dict) -> None:
    with connect() as db:
        db.execute(
            "UPDATE briefs SET status = 'ready', detail = '', brief = ? WHERE id = ?",
            (json.dumps(brief, ensure_ascii=False), brief_id),
        )


def fail_brief(brief_id: int, error: str) -> None:
    with connect() as db:
        db.execute("UPDATE briefs SET status = 'failed', error = ? WHERE id = ?", (error, brief_id))


def fail_interrupted() -> None:
    """Briefs still marked as working when the app starts were cut off when it last closed."""
    with connect() as db:
        db.execute(
            "UPDATE briefs SET status = 'failed', error = ? WHERE status = 'working'",
            ("The app closed before this brief was finished. Try again: the searches already done are saved.",),
        )


def get_brief(brief_id: int) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM briefs WHERE id = ?", (brief_id,)).fetchone()
        if row is None:
            return None
        questions = db.execute("SELECT * FROM questions WHERE brief_id = ? ORDER BY id", (brief_id,)).fetchall()
    return {
        **dict(row),
        "options": json.loads(row["options"]),
        "brief": json.loads(row["brief"]) if row["brief"] else None,
        "questions": [{"question": item["question"], **json.loads(item["answer"])} for item in questions],
    }


def list_briefs() -> list[dict]:
    with connect() as db:
        rows = db.execute("SELECT id, topic, status, created_at FROM briefs ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]


def delete_brief(brief_id: int) -> bool:
    with connect() as db:
        return db.execute("DELETE FROM briefs WHERE id = ?", (brief_id,)).rowcount > 0


def add_question(brief_id: int, question: str, answer: dict) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO questions (brief_id, question, answer, created_at) VALUES (?, ?, ?, ?)",
            (brief_id, question, json.dumps(answer, ensure_ascii=False), now().isoformat()),
        )


# ---------- Search cache ----------

def cached_search(key: str, max_age: timedelta) -> list | None:
    with connect() as db:
        row = db.execute("SELECT results, created_at FROM searches WHERE key = ?", (key,)).fetchone()
    if row is None or now() - datetime.fromisoformat(row["created_at"]) > max_age:
        return None
    return json.loads(row["results"])


def save_search(key: str, results: list) -> None:
    with connect() as db:
        db.execute(
            "INSERT OR REPLACE INTO searches (key, results, created_at) VALUES (?, ?, ?)",
            (key, json.dumps(results, ensure_ascii=False), now().isoformat()),
        )
