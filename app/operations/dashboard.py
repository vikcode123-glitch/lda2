"""Read-only dashboard counters; missing legacy tables are reported, not guessed."""
import sqlite3
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.config import config
from app.operations import policy, store, threads
from app.reminders import storage
from app.reminders.schemas import default_timezone


def overview():
    zone = ZoneInfo(default_timezone())
    day = datetime.now(zone).date()
    start = datetime.combine(day, time.min, zone).astimezone(timezone.utc).isoformat()
    end = datetime.combine(day + timedelta(days=1), time.min, zone).astimezone(timezone.utc).isoformat()
    counts = {
        "pending_tasks": None, "completed_tasks": None, "today_events": None,
        "total_notes": None, "running_jobs": None,
    }
    warnings = []
    path = (config.settings.data_dir / "assistant.db").resolve()
    queries = {
        "pending_tasks": ("SELECT COUNT(*) FROM tasks WHERE deleted_at IS NULL AND status!='completed'", ()),
        "completed_tasks": ("SELECT COUNT(*) FROM tasks WHERE deleted_at IS NULL AND status='completed'", ()),
        "today_events": ("SELECT COUNT(*) FROM events WHERE deleted_at IS NULL AND start_time<? AND end_time>?", (end, start)),
        "total_notes": ("SELECT COUNT(*) FROM notes WHERE deleted_at IS NULL", ()),
        "running_jobs": ("SELECT COUNT(*) FROM jobs WHERE status='running'", ()),
    }
    if path.is_file():
        conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=10)
        try:
            for key, (query, args) in queries.items():
                try:
                    counts[key] = conn.execute(query, args).fetchone()[0]
                except sqlite3.OperationalError:
                    warnings.append(key + " unavailable in local database schema")
        finally:
            conn.close()
    else:
        warnings.append("assistant.db not found")
    with storage.db() as conn:
        counts["active_reminders"] = conn.execute(
            "SELECT COUNT(*) FROM scheduled_reminders WHERE status='active'").fetchone()[0]
        counts["unread_notifications"] = conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE read_at IS NULL").fetchone()[0]
    policy.expiry()
    with store.db() as conn:
        counts["pending_approvals"] = conn.execute(
            "SELECT COUNT(*) FROM approvals WHERE status='pending'").fetchone()[0]
    with threads.db() as conn:
        threads.import_runs(conn)
        counts["total_conversations"] = conn.execute(
            "SELECT COUNT(*) FROM chat_threads WHERE archived=0").fetchone()[0]
    return {**counts, "date": day.isoformat(), "timezone": zone.key, "warnings": warnings}
