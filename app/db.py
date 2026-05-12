import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path("rivalwatch.db")


def init_db(path: Path | None = None):
    if path is None:
        path = DB_PATH
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            plan TEXT NOT NULL DEFAULT 'free',
            stripe_customer_id TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS monitors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            name TEXT NOT NULL,
            url TEXT NOT NULL,
            check_interval_hours INTEGER NOT NULL DEFAULT 24,
            webhook_url TEXT,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS changes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            monitor_id INTEGER NOT NULL REFERENCES monitors(id),
            detected_at TEXT NOT NULL DEFAULT (datetime('now')),
            old_content_hash TEXT NOT NULL,
            new_content_hash TEXT NOT NULL,
            diff_snippet TEXT NOT NULL,
            ai_summary TEXT,
            notified INTEGER NOT NULL DEFAULT 0
        );
    """)
    con.commit()
    con.close()


@contextmanager
def get_db(path: Path | None = None):
    if path is None:
        path = DB_PATH
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()
