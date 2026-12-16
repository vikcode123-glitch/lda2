import json
from pathlib import Path

from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.task_service import TaskService
from app.services.calendar_service import CalendarService
from app.services.workspace_service import WorkspaceService


def get_task_service(
    db: Session = Depends(get_db),
):
    return TaskService(db)


def get_calendar_service(
    db: Session = Depends(get_db),
):
    return CalendarService(db)


def get_workspace_service():
    path = Path("workspace_permissions.json")

    permissions = json.loads(
        path.read_text(encoding="utf-8")
    )

    return WorkspaceService(permissions)