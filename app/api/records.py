from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.db.database import get_db

from app.db.models import (
    Task, Event, Note, Conversation,
    Message, Workflow, Memory, Document,
)

from app.db.schemas import (
    TaskCreate, EventCreate, NoteCreate,
    ConversationCreate, MessageCreate,
    WorkflowCreate, MemoryCreate,
    DocumentCreate,
)

from app.services.record_service import RecordService
from app.services.task_service import TaskService
from app.services.calendar_service import CalendarService
from app.api.dependencies import get_task_service


router = APIRouter(prefix="/api")


class UpdateRequest(BaseModel):
    version: int = Field(ge=1)
    changes: dict


class RestoreRequest(BaseModel):
    version: int = Field(ge=1)
    expected_version: int = Field(ge=1)


def create_router(name, model, schema, service=None):
    routes = APIRouter(
        prefix=f"/{name}",
        tags=[name],
    )

    def get_service(db=Depends(get_db)):
        if service:
            return service(db)

        return RecordService(
            db, model, schema
        )

    @routes.post("/", status_code=201)
    def create(
        data: schema,
        svc=Depends(get_service),
    ):
        return svc.create(data.model_dump())

    @routes.get("/")
    def list_records(
        limit: int = Query(100, ge=1, le=100),
        offset: int = Query(0, ge=0),
        svc=Depends(get_service),
    ):
        return svc.list(limit, offset)

    @routes.get("/{record_id}")
    def get_record(
        record_id: str,
        svc=Depends(get_service),
    ):
        return svc.get(record_id)

    @routes.patch("/{record_id}")
    def update_record(
        record_id: str,
        body: UpdateRequest,
        svc=Depends(get_service),
    ):
        return svc.update(
            record_id,
            body.changes,
            body.version,
        )

    @routes.delete("/{record_id}")
    def delete_record(
        record_id: str,
        version: int = Query(..., ge=1),
        svc=Depends(get_service),
    ):
        return svc.delete(record_id, version)

    @routes.get("/{record_id}/history")
    def get_history(
        record_id: str,
        svc=Depends(get_service),
    ):
        return svc.history(record_id)

    @routes.post("/{record_id}/restore")
    def restore_record(
        record_id: str,
        body: RestoreRequest,
        svc=Depends(get_service),
    ):
        return svc.restore(
            record_id,
            body.version,
            body.expected_version,
        )

    return routes


resources = [
    ("tasks", Task, TaskCreate, TaskService),
    ("events", Event, EventCreate, CalendarService),
    ("notes", Note, NoteCreate, None),
    (
        "conversations", Conversation,
        ConversationCreate, None
    ),
    ("messages", Message, MessageCreate, None),
    ("workflows", Workflow, WorkflowCreate, None),
    ("memories", Memory, MemoryCreate, None),
    ("documents", Document, DocumentCreate, None),
]


for name, model, schema, service in resources:
    router.include_router(
        create_router(
            name, model, schema, service
        )
    )


@router.post("/tasks/{task_id}/complete")
def complete_task(
    task_id: str,
    version: int = Query(..., ge=1),
    service=Depends(get_task_service),
):
    return service.complete(task_id, version)