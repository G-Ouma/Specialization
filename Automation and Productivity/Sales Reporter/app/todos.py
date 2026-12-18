"""The morning to-do list, kept in todos.db next to the settings."""
import sqlite3
from contextlib import closing
from datetime import datetime

from app.config import DATA_DIR

TODOS_PATH = DATA_DIR / "todos.db"
MAX_LENGTH = 200

SCHEMA = """
CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    done_at TEXT NOT NULL DEFAULT ''
)
"""


def _connect():
    TODOS_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(TODOS_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute(SCHEMA)
    return connection


def _now():
    return datetime.now().isoformat(timespec="seconds")


def clean_text(text):
    return " ".join(str(text or "").split())[:MAX_LENGTH]


def add_todo(text):
    """Add a task and return its id. Raises ValueError for an empty task."""
    text = clean_text(text)
    if not text:
        raise ValueError("Type a task first.")
    with closing(_connect()) as connection, connection:
        return connection.execute("INSERT INTO todos (text, created_at) VALUES (?, ?)", (text, _now())).lastrowid


def list_todos(include_done=True):
    """Open tasks first (oldest first), then done ones (most recently finished first)."""
    query = "SELECT id, text, done, created_at, done_at FROM todos"
    if not include_done:
        query += " WHERE done = 0"
    query += " ORDER BY done, CASE WHEN done = 0 THEN created_at END, done_at DESC, id"
    with closing(_connect()) as connection:
        return [dict(row, done=bool(row["done"])) for row in connection.execute(query)]


def open_todos():
    return [todo["text"] for todo in list_todos(include_done=False)]


def set_done(todo_id, done=True):
    with closing(_connect()) as connection, connection:
        connection.execute("UPDATE todos SET done = ?, done_at = ? WHERE id = ?", (int(done), _now() if done else "", todo_id))


def delete_todo(todo_id):
    with closing(_connect()) as connection, connection:
        connection.execute("DELETE FROM todos WHERE id = ?", (todo_id,))


def clear_done():
    """Delete every finished task. Returns how many went."""
    with closing(_connect()) as connection, connection:
        return connection.execute("DELETE FROM todos WHERE done = 1").rowcount
