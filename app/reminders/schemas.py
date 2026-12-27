"""Validated reminder requests. Every supplied datetime must include an offset."""
import os
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


Repeat = Literal["once", "daily", "weekly", "monthly"]
MissedPolicy = Literal["coalesce", "skip"]
Status = Literal["active", "completed", "cancelled", "skipped", "failed"]


def default_timezone():
    # Default chosen for this project's owner; override on a different machine.
    return os.getenv("ASSISTANT_TIMEZONE", "Asia/Kolkata")


def validate_timezone(value):
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Use an IANA timezone, e.g. Asia/Kolkata") from exc
    return value


class TimezoneRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_default=True)
    timezone: str = Field(default_factory=default_timezone, min_length=1, max_length=100)
    missed_policy: MissedPolicy = "coalesce"

    @field_validator("timezone")
    @classmethod
    def check_zone(cls, value):
        return validate_timezone(value)


class ReminderCreate(TimezoneRequest):
    title: str = Field(min_length=1, max_length=200)
    message: str = Field(default="", max_length=2000)
    due_at: AwareDatetime
    repeat: Repeat = "once"

    @field_validator("due_at")
    @classmethod
    def check_due(cls, value: datetime):
        if not 1970 <= value.year <= 9998:
            raise ValueError("Datetime year must be between 1970 and 9998")
        return value.replace(microsecond=0)


class CalendarReminderCreate(TimezoneRequest):
    event_id: str = Field(min_length=1, max_length=200)
    minutes_before: int = Field(default=10, ge=0, le=10080)


class DailyBriefingCreate(TimezoneRequest):
    first_at: AwareDatetime
    title: str = Field(default="Daily briefing", min_length=1, max_length=200)

    @field_validator("first_at")
    @classmethod
    def check_first(cls, value: datetime):
        if not 1970 <= value.year <= 9998:
            raise ValueError("Datetime year must be between 1970 and 9998")
        return value.replace(microsecond=0)
