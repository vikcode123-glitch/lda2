"""Authenticated by the existing M10 LocalAccessMiddleware."""
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query

from app.reminders import service
from app.reminders.schemas import (
    ReminderCreate, CalendarReminderCreate, DailyBriefingCreate, Status,
)

router = APIRouter(prefix="/api", tags=["reminders"])
Key = Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)]


def call(fn, *args):
    try:
        return fn(*args)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        if str(exc).startswith("Idempotency key"):
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/reminders", status_code=201)
def create(data: ReminderCreate, key: Key = None):
    return call(service.create_reminder, data, key)


@router.post("/reminders/calendar", status_code=201)
def create_calendar(data: CalendarReminderCreate, key: Key = None):
    return call(service.create_calendar_reminder, data, key)


@router.post("/reminders/daily-briefing", status_code=201)
def create_briefing(data: DailyBriefingCreate, key: Key = None):
    return call(service.create_daily_briefing, data, key)


@router.get("/reminders")
def reminders(status: Status | None = None, limit: int = Query(100, ge=1, le=200)):
    return service.list_reminders(status, limit)


@router.get("/reminders/{reminder_id}")
def reminder(reminder_id: str):
    return call(service.get_reminder, reminder_id)


@router.post("/reminders/{reminder_id}/cancel")
def cancel(reminder_id: str):
    return call(service.cancel_reminder, reminder_id)


@router.post("/reminders/{reminder_id}/retry")
def retry(reminder_id: str):
    return call(service.retry_reminder, reminder_id)


@router.get("/reminders/{reminder_id}/history")
def reminder_history(reminder_id: str, limit: int = Query(100, ge=1, le=200)):
    return call(service.list_history, reminder_id, limit)


@router.get("/notifications")
def notifications(unread_only: bool = False, limit: int = Query(100, ge=1, le=200)):
    return service.list_notifications(unread_only, limit)


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: str):
    return call(service.mark_read, notification_id)
