import sqlite3
from contextlib import closing
from datetime import datetime

from app.config import BASE_DIR, DATA_DIR, copy_legacy_file

HISTORY_PATH = DATA_DIR / "report_history.db"
LEGACY_HISTORY_PATH = BASE_DIR / "report_history.db"

SENT = "sent"
FAILED = "failed"

COLUMNS = [
    "sent_at", "status", "period", "recipients", "subject", "currency",
    "total_revenue", "transactions", "top_item", "low_stock_count", "error", "html",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sent_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('sent', 'failed')),
    period TEXT NOT NULL DEFAULT '',
    recipients TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL DEFAULT '',
    currency TEXT NOT NULL DEFAULT '',
    total_revenue REAL NOT NULL DEFAULT 0,
    transactions INTEGER NOT NULL DEFAULT 0,
    top_item TEXT NOT NULL DEFAULT '',
    low_stock_count INTEGER NOT NULL DEFAULT 0,
    error TEXT NOT NULL DEFAULT '',
    html TEXT NOT NULL DEFAULT ''
)
"""


def _connect():
    copy_legacy_file(LEGACY_HISTORY_PATH, HISTORY_PATH)
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(HISTORY_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute(SCHEMA)
    return connection


def record_report(status, *, period="", recipients=(), subject="", currency="", metrics=None,
                  low_stock_count=0, error="", html="", sent_at=None):
    """Save one send attempt and return its id."""
    if status not in (SENT, FAILED):
        raise ValueError("Status must be 'sent' or 'failed'.")

    metrics = metrics or {}
    values = {
        "sent_at": (sent_at or datetime.now()).isoformat(timespec="seconds"),
        "status": status,
        "period": period,
        "recipients": ", ".join(recipients) if not isinstance(recipients, str) else recipients,
        "subject": subject,
        "currency": currency,
        "total_revenue": float(metrics.get("total_revenue", 0)),
        "transactions": int(metrics.get("total_transactions", 0)),
        "top_item": str(metrics.get("top_selling_item", "")),
        "low_stock_count": int(low_stock_count),
        "error": error,
        "html": html,
    }

    placeholders = ", ".join("?" for _ in COLUMNS)
    with closing(_connect()) as connection, connection:
        cursor = connection.execute(
            f"INSERT INTO reports ({', '.join(COLUMNS)}) VALUES ({placeholders})",
            [values[column] for column in COLUMNS],
        )
        return cursor.lastrowid


def list_reports(status=None, limit=500):
    """Newest first. Leaves out the stored email to keep the list light."""
    query = "SELECT id, sent_at, status, period, recipients, subject, currency, total_revenue, transactions, top_item, low_stock_count, error FROM reports"
    params = []
    if status:
        query += " WHERE status = ?"
        params.append(status)
    query += " ORDER BY sent_at DESC, id DESC LIMIT ?"
    params.append(limit)

    with closing(_connect()) as connection:
        return [dict(row) for row in connection.execute(query, params)]


def get_report(report_id):
    with closing(_connect()) as connection:
        row = connection.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    return dict(row) if row else None
