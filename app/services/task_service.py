from sqlalchemy import select, func

from app.db.models import Task
from app.db.schemas import TaskCreate
from app.db.repository import snapshot
from app.services.record_service import RecordService


class TaskService(RecordService):
    def __init__(self, db):
        super().__init__(db, Task, TaskCreate)
        self.db = db

    def create(self, data):
        validated = TaskCreate.model_validate(
            data
        ).model_dump()

        validated["title"] = " ".join(
            validated["title"].split()
        )

        if not validated["title"]:
            raise ValueError("Task title is required")

        existing = self.db.scalar(
            select(Task).where(
                func.lower(Task.title)
                == validated["title"].lower(),
                Task.due_date == validated["due_date"],
                Task.deleted_at.is_(None),
                Task.status != "completed",
            ).limit(1)
        )

        if existing:
            return {
                **snapshot(existing),
                "duplicate": True,
            }

        return {
            **super().create(validated),
            "duplicate": False,
        }

    def complete(self, task_id, version):
        return self.update(
            task_id,
            {"status": "completed"},
            version,
        )