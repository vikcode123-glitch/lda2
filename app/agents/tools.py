from langchain_core.tools import tool

from app.db.database import SessionLocal
from app.db.schemas import TaskCreate

from app.services.task_service import TaskService
from app.services.calendar_service import CalendarService


@tool
def create_task(
    title: str,
    description: str = "",
    priority: str = "medium"
) -> dict:
    """Create a new task with low, medium or high priority."""

    with SessionLocal() as db:
        service = TaskService(db)

        data = TaskCreate(
            title=title,
            description=description,
            priority=priority
        )

        result = service.create(data)

        return {
            "result": result
        }


@tool
def list_tasks() -> list:
    """Retrieve existing tasks from the database."""

    with SessionLocal() as db:
        service = TaskService(db)
        return service.list(limit=100, offset=0)


@tool
def list_events() -> list:
    """Retrieve existing calendar events."""

    with SessionLocal() as db:
        service = CalendarService(db)
        return service.list(limit=100, offset=0)


BASE_TOOLS = [
    create_task,
    list_tasks,
    list_events
]