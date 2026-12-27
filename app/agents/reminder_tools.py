"""AI tool adapters; all writes require approval through M10 policy."""
from typing import Literal

from langchain_core.tools import tool

from app.reminders import service
from app.reminders.schemas import default_timezone


@tool
def create_reminder(
    title: str,
    due_at: str,
    message: str = "",
    timezone: str = default_timezone(),
    repeat: Literal["once", "daily", "weekly", "monthly"] = "once",
    missed_policy: Literal["coalesce", "skip"] = "coalesce",
) -> dict:
    """Schedule a reminder, using an ISO datetime with UTC offset. Ask if time is unclear."""
    return service.create_reminder({
        "title": title, "message": message, "due_at": due_at,
        "timezone": timezone, "repeat": repeat, "missed_policy": missed_policy,
    })


@tool
def create_calendar_reminder(
    event_id: str, minutes_before: int = 10,
    timezone: str = default_timezone(),
) -> dict:
    """Remind about an existing calendar event, using its real ID from list_events."""
    return service.create_calendar_reminder({
        "event_id": event_id, "minutes_before": minutes_before, "timezone": timezone,
    })


@tool
def schedule_daily_briefing(
    first_at: str, timezone: str = default_timezone(),
) -> dict:
    """Schedule a daily local summary of calendar events and unfinished due tasks."""
    return service.create_daily_briefing({"first_at": first_at, "timezone": timezone})


@tool
def list_reminders(
    status: Literal["active", "completed", "cancelled", "skipped", "failed"] | None = None,
) -> list:
    """List saved reminder schedules, their IDs, next times, and statuses."""
    return service.list_reminders(status=status, limit=50)


@tool
def cancel_reminder(reminder_id: str) -> dict:
    """Cancel an existing reminder by its real ID; past notifications remain."""
    return service.cancel_reminder(reminder_id)


REMINDER_TOOLS = [
    create_reminder, create_calendar_reminder, schedule_daily_briefing,
    list_reminders, cancel_reminder,
]
