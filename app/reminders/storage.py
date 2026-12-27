"""Local scheduled-job queue; no changes to the M2 Alembic schema."""
import sqlite3
from contextlib import contextmanager

from app.core.config import config


SCHEMA = """
CREATE TABLE IF NOT EXISTS scheduled_reminders (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    timezone TEXT NOT NULL,
    anchor_local TEXT NOT NULL,
    anchor_fold INTEGER NOT NULL DEFAULT 0,
    repeat_rule TEXT NOT NULL,
    missed_policy TEXT NOT NULL,
    next_index INTEGER NOT NULL DEFAULT 0,
    next_at INTEGER,
    event_id TEXT,
    minutes_before INTEGER,
    status TEXT NOT NULL DEFAULT 'active',
    failures INTEGER NOT NULL DEFAULT 0,
    retry_after INTEGER NOT NULL DEFAULT 0,
    revision INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    request_key TEXT UNIQUE,
    fingerprint TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reminder_due
    ON scheduled_reminders(status, next_at, retry_after);
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    reminder_id TEXT NOT NULL REFERENCES scheduled_reminders(id),
    occurrence INTEGER NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    scheduled_at INTEGER NOT NULL,
    triggered_at INTEGER NOT NULL,
    occurrences INTEGER NOT NULL,
    event_id TEXT,
    data TEXT NOT NULL,
    read_at INTEGER,
    UNIQUE(reminder_id, occurrence)
);
CREATE INDEX IF NOT EXISTS idx_notification_unread
    ON notifications(read_at, triggered_at);
CREATE TABLE IF NOT EXISTS reminder_history (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    reminder_id TEXT NOT NULL REFERENCES scheduled_reminders(id),
    event TEXT NOT NULL,
    stamp INTEGER NOT NULL,
    detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reminder_history
    ON reminder_history(reminder_id, seq);
"""


@contextmanager
def db():
    path = config.settings.data_dir / "reminders.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
