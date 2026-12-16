from sqlalchemy import select

from app.db.models import Event
from app.db.schemas import EventCreate
from app.db.repository import snapshot
from app.services.record_service import RecordService
from app.core.exceptions import ConflictError


class CalendarService(RecordService):
    def __init__(self, db):
        super().__init__(db, Event, EventCreate)
        self.db = db

    def check_conflicts(self, start, end, exclude=None):
        query = select(Event).where(
            Event.deleted_at.is_(None),
            Event.start_time < end,
            Event.end_time > start,
        )

        if exclude:
            query = query.where(
                Event.id != exclude
            )

        return list(self.db.scalars(query))

    def create(self, data):
        data = EventCreate.model_validate(
            data
        ).model_dump()

        conflicts = self.check_conflicts(
            data["start_time"],
            data["end_time"],
        )

        if conflicts:
            raise ConflictError(
                "Calendar event overlaps another event"
            )

        return super().create(data)

    def update(self, record_id, data, version):
        current = snapshot(
            self.repo.get(record_id)
        )

        if current["version"] != version:
            raise ConflictError("Version mismatch")

        current.update(data)

        validated = EventCreate.model_validate(
            current
        ).model_dump()

        conflicts = self.check_conflicts(
            validated["start_time"],
            validated["end_time"],
            exclude=record_id,
        )

        if conflicts:
            raise ConflictError(
                "Calendar event overlaps another event"
            )

        return super().update(
            record_id, data, version
        )