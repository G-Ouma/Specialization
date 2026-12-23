"""Saved briefs and cached searches.

On your own computer they live in one small SQLite file. Online they live in PostgreSQL, because the server's own disk
is wiped whenever it restarts.
"""
import json
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy import Column, ForeignKey, Integer, MetaData, String, Table, Text, create_engine, delete, event, insert, select, update
from sqlalchemy.exc import IntegrityError

from app import config

metadata = MetaData()
briefs = Table(
    "briefs", metadata,
    Column("id", Integer, primary_key=True),
    Column("topic", Text, nullable=False),
    Column("options", Text, nullable=False),
    Column("status", String(20), nullable=False),
    Column("step", String(20), nullable=False, default=""),
    Column("detail", Text, nullable=False, default=""),
    Column("error", Text, nullable=False, default=""),
    Column("brief", Text),
    Column("created_at", String(40), nullable=False),
    sqlite_autoincrement=True,
)
questions = Table(
    "questions", metadata,
    Column("id", Integer, primary_key=True),
    Column("brief_id", Integer, ForeignKey("briefs.id", ondelete="CASCADE"), nullable=False),
    Column("question", Text, nullable=False),
    Column("answer", Text, nullable=False),
    Column("created_at", String(40), nullable=False),
    sqlite_autoincrement=True,
)
searches = Table(
    "searches", metadata,
    Column("key", String(64), primary_key=True),
    Column("results", Text, nullable=False),
    Column("created_at", String(40), nullable=False),
)

engines = {}


def database_url() -> str:
    """BRIEFS_DATABASE_URL when it's set, not DATABASE_URL: in this repository that one belongs to the scouting tool."""
    url = (os.getenv("BRIEFS_DATABASE_URL") or "").strip()
    if url:
        return "postgresql+psycopg://" + url.split("://", 1)[-1]
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{config.DATA_DIR / 'briefs.db'}"


def get_engine():
    url = database_url()
    if url not in engines:
        # pool_pre_ping: a hosted database drops idle connections, so check before using one
        engine = create_engine(url, pool_pre_ping=True)
        if engine.dialect.name == "sqlite":
            event.listen(engine, "connect", lambda connection, record: connection.execute("PRAGMA foreign_keys = ON"))
        metadata.create_all(engine)
        engines[url] = engine
    return engines[url]


@contextmanager
def connect():
    """A connection that commits when the block ends and rolls back on an error."""
    with get_engine().begin() as connection:
        yield connection


def now() -> datetime:
    return datetime.now(timezone.utc)


# ---------- Briefs ----------

def add_brief(topic: str, options: dict) -> int:
    with connect() as db:
        return db.execute(insert(briefs).values(
            topic=topic, options=json.dumps(options), status="working", created_at=now().isoformat(),
        )).inserted_primary_key[0]


def change_brief(brief_id: int, **values) -> None:
    with connect() as db:
        db.execute(update(briefs).where(briefs.c.id == brief_id).values(**values))


def set_progress(brief_id: int, step: str, detail: str) -> None:
    change_brief(brief_id, step=step, detail=detail)


def finish_brief(brief_id: int, brief: dict) -> None:
    change_brief(brief_id, status="ready", detail="", error="", brief=json.dumps(brief, ensure_ascii=False))


def fail_brief(brief_id: int, error: str) -> None:
    change_brief(brief_id, status="failed", error=error)


def fail_interrupted() -> None:
    """Briefs still marked as working when the app starts were cut off when it last closed."""
    with connect() as db:
        db.execute(update(briefs).where(briefs.c.status == "working").values(
            status="failed", error="The app closed before this brief was finished. Try again: the searches already done are saved.",
        ))


def get_brief(brief_id: int) -> dict | None:
    with connect() as db:
        row = db.execute(select(briefs).where(briefs.c.id == brief_id)).mappings().first()
        if row is None:
            return None
        asked = db.execute(select(questions).where(questions.c.brief_id == brief_id).order_by(questions.c.id)).mappings().all()
    return {
        **row,
        "options": json.loads(row["options"]),
        "brief": json.loads(row["brief"]) if row["brief"] else None,
        "questions": [{"question": item["question"], **json.loads(item["answer"])} for item in asked],
    }


def list_briefs() -> list[dict]:
    with connect() as db:
        rows = db.execute(select(briefs.c.id, briefs.c.topic, briefs.c.status, briefs.c.created_at).order_by(briefs.c.id.desc()))
        return [dict(row) for row in rows.mappings()]


def delete_brief(brief_id: int) -> bool:
    with connect() as db:
        return db.execute(delete(briefs).where(briefs.c.id == brief_id)).rowcount > 0


def add_question(brief_id: int, question: str, answer: dict) -> None:
    with connect() as db:
        db.execute(insert(questions).values(
            brief_id=brief_id, question=question, answer=json.dumps(answer, ensure_ascii=False), created_at=now().isoformat(),
        ))


# ---------- Search cache ----------

def cached_search(key: str, max_age: timedelta) -> list | None:
    with connect() as db:
        row = db.execute(select(searches).where(searches.c.key == key)).mappings().first()
    if row is None or now() - datetime.fromisoformat(row["created_at"]) > max_age:
        return None
    return json.loads(row["results"])


def save_search(key: str, results: list) -> None:
    values = {"results": json.dumps(results, ensure_ascii=False), "created_at": now().isoformat()}
    try:
        with connect() as db:
            if db.execute(update(searches).where(searches.c.key == key).values(**values)).rowcount == 0:
                db.execute(insert(searches).values(key=key, **values))
    except IntegrityError:
        pass  # another brief saved the same search at the same moment
