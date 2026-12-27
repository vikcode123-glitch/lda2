"""Read-only adapters to the existing M2/M3 task and calendar data."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def read_event(event_id):
    from app.db.database import SessionLocal
    from app.db.models import Event

    with SessionLocal() as db:
        event = db.get(Event, event_id)
        if event is None or event.deleted_at is not None:
            raise LookupError("Calendar event not found")
        return {
            "id": event.id, "title": event.title,
            "start_time": event.start_time, "end_time": event.end_time,
        }


def parse_event_start(event):
    value = event["start_time"]
    instant = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Existing calendar event requires a timezone-aware start")
    return instant


def build_briefing(zone_name, now):
    from sqlalchemy import select, func
    from app.db.database import SessionLocal
    from app.db.models import Task, Event

    zone = ZoneInfo(zone_name)
    day = datetime.fromtimestamp(now, zone).date()
    start = datetime.combine(day, time.min, zone).astimezone(timezone.utc).isoformat()
    end = datetime.combine(day + timedelta(days=1), time.min, zone).astimezone(
        timezone.utc
    ).isoformat()
    event_filter = (
        Event.deleted_at.is_(None),
        Event.start_time < end,
        Event.end_time > start,
    )
    task_filter = (
        Task.deleted_at.is_(None),
        Task.status != "completed",
        Task.due_date.is_not(None),
        Task.due_date < end,
    )
    with SessionLocal() as db:
        events = list(db.scalars(select(Event).where(*event_filter)
                                 .order_by(Event.start_time, Event.id).limit(20)))
        tasks = list(db.scalars(select(Task).where(*task_filter)
                                .order_by(Task.due_date, Task.id).limit(20)))
        event_count = db.scalar(select(func.count()).select_from(Event).where(*event_filter))
        task_count = db.scalar(select(func.count()).select_from(Task).where(*task_filter))
        return {
            "date": day.isoformat(),
            "timezone": zone_name,
            "event_count": event_count,
            "task_count": task_count,
            "events": [{"id": e.id, "title": e.title, "start_time": e.start_time,
                        "end_time": e.end_time} for e in events],
            "tasks": [{"id": t.id, "title": t.title, "due_date": t.due_date,
                       "priority": t.priority} for t in tasks],
            "truncated": event_count > len(events) or task_count > len(tasks),
        }
