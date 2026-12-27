from typing import Literal

from langchain_core.tools import tool

from app.db.database import SessionLocal

from app.db.models import Note

from app.db.schemas import (
    TaskCreate,
    EventCreate,
    NoteCreate
)

from app.services.task_service import TaskService

from app.services.calendar_service import CalendarService

from app.services.record_service import RecordService

from app.api.dependencies import get_workspace_service


@tool
def create_task(
    title: str,
    description: str = "",
    priority: Literal[
        "low", "medium", "high"
    ] = "medium",
    due_date: str | None = None
) -> dict:
    """Create a task when explicitly requested by the user."""

    with SessionLocal() as db:

        service = TaskService(db)

        data = TaskCreate(
            title=title,
            description=description,
            priority=priority,
            due_date=due_date
        )

        return {
            "result": service.create(data)
        }


@tool
def list_tasks() -> dict:
    """Retrieve existing tasks and their statuses."""

    with SessionLocal() as db:

        service = TaskService(db)

        return {
            "tasks": service.list(
                limit=100,
                offset=0
            )
        }


@tool
def get_task(task_id: str) -> dict:
    """Retrieve a specific task using its ID."""

    with SessionLocal() as db:

        service = TaskService(db)

        return {
            "task": service.get(task_id)
        }


@tool
def complete_task(
    task_id: str,
    expected_version: int
) -> dict:
    """
    Complete a task when explicitly requested.

    Retrieve the task first to obtain its current version.
    """

    with SessionLocal() as db:

        service = TaskService(db)

        return {
            "result": service.complete(
                task_id,
                expected_version
            )
        }


@tool
def update_task(
    task_id: str,
    expected_version: int,
    title: str | None = None,
    description: str | None = None,
    priority: Literal[
        "low", "medium", "high"
    ] | None = None,
    status: Literal[
        "todo", "in_progress", "completed"
    ] | None = None
) -> dict:
    """
    Update a task when explicitly requested.

    Retrieve the current task version before updating.
    """

    changes = {
        "title": title,
        "description": description,
        "priority": priority,
        "status": status
    }

    changes = {
        key: value
        for key, value in changes.items()
        if value is not None
    }

    if not changes:

        return {
            "message": "No changes provided."
        }

    with SessionLocal() as db:

        service = TaskService(db)

        current = service.get(task_id)

        # Validate merged task data before updating.

        TaskCreate.model_validate({
            **current,
            **changes
        })

        return {
            "result": service.update(
                task_id,
                changes,
                expected_version
            )
        }


@tool
def list_events() -> dict:
    """Retrieve existing calendar events."""

    with SessionLocal() as db:

        service = CalendarService(db)

        return {
            "events": service.list(
                limit=100,
                offset=0
            )
        }


@tool
def create_event(
    title: str,
    start_time: str,
    end_time: str,
    description: str = ""
) -> dict:
    """
    Create a calendar event when explicitly requested.

    Start and end times must include timezone information.
    """

    with SessionLocal() as db:

        service = CalendarService(db)

        data = EventCreate(
            title=title,
            start_time=start_time,
            end_time=end_time,
            description=description
        )

        return {
            "result": service.create(data)
        }


@tool
def create_note(
    title: str,
    content: str
) -> dict:
    """Create a note when explicitly requested."""

    with SessionLocal() as db:

        service = RecordService(
            db,
            Note,
            NoteCreate
        )

        data = NoteCreate(
            title=title,
            content=content
        )

        return {
            "result": service.create(data)
        }


@tool
def list_notes() -> dict:
    """Retrieve saved notes."""

    with SessionLocal() as db:

        service = RecordService(
            db,
            Note,
            NoteCreate
        )

        return {
            "notes": service.list(
                limit=100,
                offset=0
            )
        }


@tool
def read_workspace_file(path: str) -> dict:
    """
    Read a permitted UTF-8 text file from the workspace.

    File permissions are enforced by WorkspaceService.
    """

    service = get_workspace_service()

    return {
        "path": path,
        "content": service.read(path)
    }


@tool
def list_workspace_files(
    path: str = "workspace"
) -> dict:
    """List files within a permitted workspace directory."""

    service = get_workspace_service()

    return {
        "files": service.list_files(path)
    }


BASE_TOOLS = [
    create_task,
    list_tasks,
    get_task,
    complete_task,
    update_task,
    list_events,
    create_event,
    create_note,
    list_notes,
    read_workspace_file,
    list_workspace_files
]