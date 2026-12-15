from datetime import datetime, timezone
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    AwareDatetime,
    model_validator,
    field_serializer,
)


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""

    status: Literal[
        "todo", "in_progress", "completed"
    ] = "todo"

    priority: Literal[
        "low", "medium", "high"
    ] = "medium"

    due_date: AwareDatetime | None = None

    @field_serializer("due_date")
    def serialize_date(self, value):
        if value is None:
            return None

        return value.astimezone(
            timezone.utc
        ).isoformat()


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str


class EventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    start_time: AwareDatetime
    end_time: AwareDatetime
    description: str = ""

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_time <= self.start_time:
            raise ValueError(
                "End time must be after start time"
            )

        return self

    @field_serializer("start_time", "end_time")
    def serialize_dates(self, value: datetime):
        return value.astimezone(
            timezone.utc
        ).isoformat()


class ConversationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class MessageCreate(BaseModel):
    conversation_id: str

    role: Literal[
        "user", "assistant", "system"
    ]

    content: str


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    definition: dict
    enabled: bool = False


class MemoryCreate(BaseModel):
    key: str
    value: str
    source: str

    confidence: float = Field(
        default=0.5,
        ge=0,
        le=1,
    )


class DocumentCreate(BaseModel):
    title: str
    path: str
    content: str = ""