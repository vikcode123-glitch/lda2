"""Persistent reminders, read/unread notifications, transactional delivery."""
import hashlib
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.reminders import storage, recurrence, calendar_data
from app.reminders.schemas import ReminderCreate, CalendarReminderCreate, DailyBriefingCreate

logger = logging.getLogger(__name__)
GRACE_SECONDS = 60
MAX_FAILURES = 5


def clock():
    return int(time.time())


def new_id():
    return str(uuid4())


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def history(conn, reminder_id, event, stamp, detail=None):
    conn.execute(
        "INSERT INTO reminder_history(reminder_id,event,stamp,detail) VALUES(?,?,?,?)",
        (reminder_id, event, stamp, encode(detail or {})),
    )


def public_reminder(row):
    result = dict(row)
    result.pop("fingerprint", None)
    result.pop("request_key", None)
    for key in ("created_at", "updated_at", "next_at", "retry_after"):
        result[key] = recurrence.iso(result[key]) if result[key] else None
    return result


def public_notification(row):
    result = dict(row)
    result["data"] = json.loads(result["data"])
    for key in ("scheduled_at", "triggered_at", "read_at"):
        result[key] = recurrence.iso(result[key])
    return result


def _load(reminder_id):
    with storage.db() as conn:
        row = conn.execute("SELECT * FROM scheduled_reminders WHERE id=?",
                           (reminder_id,)).fetchone()
    if row is None:
        raise LookupError("Reminder not found")
    return dict(row)


def get_reminder(reminder_id):
    return public_reminder(_load(reminder_id))


def list_reminders(status=None, limit=100):
    with storage.db() as conn:
        rows = conn.execute(
            """SELECT * FROM scheduled_reminders
               WHERE (? IS NULL OR status=?)
               ORDER BY (next_at IS NULL), next_at, created_at DESC LIMIT ?""",
            (status, status, limit),
        ).fetchall()
    return [public_reminder(row) for row in rows]


def _create(kind, request, title, message, instant, repeat_rule,
            event_id=None, minutes_before=None, request_key=None):
    wall, fold = recurrence.anchor(instant, request.timezone)
    first = int(instant.timestamp())
    fingerprint = hashlib.sha256(
        encode([kind, request.model_dump(mode="json")]).encode()
    ).hexdigest()
    stamp = clock()
    reminder_id = new_id()
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if request_key:
            found = conn.execute(
                "SELECT * FROM scheduled_reminders WHERE request_key=?", (request_key,)
            ).fetchone()
            if found:
                if found["fingerprint"] != fingerprint:
                    raise ValueError("Idempotency key already used with different data")
                return public_reminder(found)
        conn.execute("""
            INSERT INTO scheduled_reminders (
                id,kind,title,message,timezone,anchor_local,anchor_fold,repeat_rule,
                missed_policy,next_at,event_id,minutes_before,created_at,updated_at,
                request_key,fingerprint
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (reminder_id, kind, title, message, request.timezone, wall, fold,
              repeat_rule, request.missed_policy, first, event_id, minutes_before,
              stamp, stamp, request_key, fingerprint))
        history(conn, reminder_id, "created", stamp)
    return get_reminder(reminder_id)


def create_reminder(data, request_key=None):
    request = ReminderCreate.model_validate(data)
    return _create("reminder", request, request.title, request.message,
                   request.due_at, request.repeat, request_key=request_key)


def create_calendar_reminder(data, request_key=None, event_reader=None):
    request = CalendarReminderCreate.model_validate(data)
    event = (event_reader or calendar_data.read_event)(request.event_id)
    instant = calendar_data.parse_event_start(event) - timedelta(minutes=request.minutes_before)
    return _create("calendar", request, "Calendar: " + event["title"], "",
                   instant, "once", event_id=request.event_id,
                   minutes_before=request.minutes_before, request_key=request_key)


def create_daily_briefing(data, request_key=None):
    request = DailyBriefingCreate.model_validate(data)
    return _create("briefing", request, request.title, "", request.first_at,
                   "daily", request_key=request_key)


def cancel_reminder(reminder_id):
    stamp = clock()
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT status FROM scheduled_reminders WHERE id=?",
                           (reminder_id,)).fetchone()
        if row is None:
            raise LookupError("Reminder not found")
        if row["status"] not in {"cancelled", "completed", "skipped"}:
            conn.execute("""UPDATE scheduled_reminders SET status='cancelled',
                            next_at=NULL,updated_at=?,revision=revision+1 WHERE id=?""",
                         (stamp, reminder_id))
            history(conn, reminder_id, "cancelled", stamp)
    return get_reminder(reminder_id)


def retry_reminder(reminder_id):
    stamp = clock()
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        changed = conn.execute("""
            UPDATE scheduled_reminders SET status='active',failures=0,retry_after=0,
                updated_at=?,revision=revision+1
            WHERE id=? AND status='failed'
        """, (stamp, reminder_id)).rowcount
        if not changed:
            raise ValueError("Only failed reminders can be retried")
        history(conn, reminder_id, "manual_retry", stamp)
    return get_reminder(reminder_id)


def list_history(reminder_id, limit=100):
    _load(reminder_id)
    with storage.db() as conn:
        rows = conn.execute("""SELECT * FROM reminder_history WHERE reminder_id=?
                               ORDER BY seq DESC LIMIT ?""", (reminder_id, limit)).fetchall()
    return [{**dict(row), "stamp": recurrence.iso(row["stamp"]),
             "detail": json.loads(row["detail"])} for row in rows]


def list_notifications(unread_only=False, limit=100):
    with storage.db() as conn:
        rows = conn.execute("""
            SELECT * FROM notifications WHERE (?=0 OR read_at IS NULL)
            ORDER BY triggered_at DESC, id DESC LIMIT ?
        """, (int(unread_only), limit)).fetchall()
    return [public_notification(row) for row in rows]


def mark_read(notification_id):
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE notifications SET read_at=COALESCE(read_at,?) WHERE id=?",
                     (clock(), notification_id))
        row = conn.execute("SELECT * FROM notifications WHERE id=?",
                           (notification_id,)).fetchone()
        if row is None:
            raise LookupError("Notification not found")
    return public_notification(row)


def _failure(row, now, exc):
    # No message or private task contents are written to logs.
    failures = row["failures"] + 1
    failed = failures >= MAX_FAILURES
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        changed = conn.execute("""
            UPDATE scheduled_reminders SET failures=?,retry_after=?,status=?,
                updated_at=?,revision=revision+1 WHERE id=? AND revision=? AND status='active'
        """, (failures, now + min(300, 10 * 2 ** (failures - 1)),
              "failed" if failed else "active", now, row["id"], row["revision"])).rowcount
        if changed:
            history(conn, row["id"], "failed" if failed else "retry", now,
                    {"error": type(exc).__name__, "attempt": failures})
    logger.warning("Reminder %s processing failed (%s)", row["id"], type(exc).__name__)


def _sync_event(row, now, event_reader):
    try:
        event = event_reader(row["event_id"])
    except LookupError:
        with storage.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            changed = conn.execute("""
                UPDATE scheduled_reminders SET status='cancelled',next_at=NULL,
                    updated_at=?,revision=revision+1 WHERE id=? AND revision=? AND status='active'
            """, (now, row["id"], row["revision"])).rowcount
            if changed:
                history(conn, row["id"], "event_deleted", now)
        return None, None
    instant = calendar_data.parse_event_start(event) - timedelta(minutes=row["minutes_before"])
    due = int(instant.timestamp())
    title = "Calendar: " + event["title"]
    if due != row["next_at"] or title != row["title"]:
        wall, fold = recurrence.anchor(instant, row["timezone"])
        with storage.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            changed = conn.execute("""
                UPDATE scheduled_reminders SET next_at=?,anchor_local=?,anchor_fold=?,title=?,
                    updated_at=?,revision=revision+1 WHERE id=? AND revision=? AND status='active'
            """, (due, wall, fold, title, now, row["id"], row["revision"])).rowcount
            if not changed:
                return None, None
            history(conn, row["id"], "event_updated", now, {"next_at": recurrence.iso(due)})
        row = _load(row["id"])
    return row, event


def process_reminder(reminder_id, now=None, event_reader=None, briefing_builder=None):
    now = clock() if now is None else int(now)
    event_reader = event_reader or calendar_data.read_event
    briefing_builder = briefing_builder or calendar_data.build_briefing
    row = _load(reminder_id)
    if row["status"] != "active" or row["retry_after"] > now:
        return False
    try:
        event = None
        if row["kind"] == "calendar":
            row, event = _sync_event(row, now, event_reader)
            if row is None:
                return False
        if row["status"] != "active" or row["next_at"] is None or row["next_at"] > now:
            return False
        last = recurrence.last_due_index(row, now)
        due = recurrence.occurrence_at(row, last)
        count = last - row["next_index"] + 1
        skip = row["missed_policy"] == "skip" and now - due > GRACE_SECONDS
        next_at = None if row["repeat_rule"] == "once" else recurrence.occurrence_at(row, last + 1)
        message = row["message"] or row["title"]
        payload = {}
        if not skip and row["kind"] == "briefing":
            payload = briefing_builder(row["timezone"], now)
            message = (f"{payload['date']}: {payload['event_count']} calendar event(s), "
                       f"{payload['task_count']} unfinished task(s) due today or earlier.")
        elif not skip and event:
            payload = event
            message = f"Event starts at {event['start_time']}."
        with storage.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            # A concurrent cancellation/reschedule/delivery invalidates our snapshot.
            current = conn.execute("SELECT status,revision FROM scheduled_reminders WHERE id=?",
                                   (row["id"],)).fetchone()
            if current["status"] != "active" or current["revision"] != row["revision"]:
                return False
            if not skip:
                conn.execute("""
                    INSERT INTO notifications (
                        id,reminder_id,occurrence,kind,title,message,scheduled_at,triggered_at,
                        occurrences,event_id,data
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """, (new_id(), row["id"], last, row["kind"], row["title"], message,
                      due, now, count, row["event_id"], encode(payload)))
            status = "active" if next_at is not None else ("skipped" if skip else "completed")
            conn.execute("""
                UPDATE scheduled_reminders SET next_index=?,next_at=?,status=?,failures=0,
                    retry_after=0,updated_at=?,revision=revision+1 WHERE id=?
            """, (last + 1, next_at, status, now, row["id"]))
            history(conn, row["id"], "skipped" if skip else "triggered", now,
                    {"scheduled_at": recurrence.iso(due), "occurrences": count,
                     "late_seconds": now - due})
        logger.info("Reminder %s %s (%s occurrence(s))",
                    row["id"], "skipped" if skip else "triggered", count)
        return not skip
    except Exception as exc:
        if row is not None:
            _failure(row, now, exc)
        return False


def tick(now=None, event_reader=None, briefing_builder=None, batch_size=100):
    now = clock() if now is None else int(now)
    with storage.db() as conn:
        # Calendar schedules are checked even before their due time,
        # because the source event may have moved earlier.
        due = conn.execute("""
            SELECT id FROM scheduled_reminders WHERE status='active' AND retry_after<=?
                AND kind!='calendar' AND next_at<=?
            ORDER BY next_at LIMIT ?
        """, (now, now, batch_size)).fetchall()
        calendar = conn.execute("""
            SELECT id FROM scheduled_reminders WHERE status='active' AND retry_after<=?
                AND kind='calendar'
        """, (now,)).fetchall()
    return sum(process_reminder(row["id"], now, event_reader, briefing_builder)
               for row in [*due, *calendar])
