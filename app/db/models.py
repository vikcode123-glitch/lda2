from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    String,
    Text,
    Integer,
    Float,
    Boolean,
    ForeignKey,
    JSON,
)
from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from app.db.database import Base


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def new_id():
    return str(uuid4())


class RecordMixin:
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    created_at: Mapped[str] = mapped_column(
        String,
        default=utc_now,
    )

    updated_at: Mapped[str] = mapped_column(
        String,
        default=utc_now,
        onupdate=utc_now,
    )

    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
    )

    deleted_at: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
        default=None,
    )


class Task(RecordMixin, Base):
    __tablename__ = "tasks"

    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(
        Text, default=""
    )
    status: Mapped[str] = mapped_column(
        String, default="todo"
    )
    due_date: Mapped[str | None] = mapped_column(
        String, nullable=True
    )
    priority: Mapped[str] = mapped_column(
        String, default="medium"
    )


class Event(RecordMixin, Base):
    __tablename__ = "events"

    title: Mapped[str] = mapped_column(String(200))
    start_time: Mapped[str] = mapped_column(String)
    end_time: Mapped[str] = mapped_column(String)
    description: Mapped[str] = mapped_column(
        Text, default=""
    )


class Note(RecordMixin, Base):
    __tablename__ = "notes"

    title: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)


class Conversation(RecordMixin, Base):
    __tablename__ = "conversations"

    title: Mapped[str] = mapped_column(String(200))

    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )


class Message(RecordMixin, Base):
    __tablename__ = "messages"

    conversation_id: Mapped[str] = mapped_column(
        ForeignKey(
            "conversations.id",
            ondelete="CASCADE",
        ),
        index=True,
    )

    role: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)

    conversation: Mapped["Conversation"] = relationship(
        back_populates="messages"
    )


class Workflow(RecordMixin, Base):
    __tablename__ = "workflows"

    name: Mapped[str] = mapped_column(String(200))
    definition: Mapped[dict] = mapped_column(JSON)

    enabled: Mapped[bool] = mapped_column(
        Boolean, default=False
    )


class Memory(RecordMixin, Base):
    __tablename__ = "memories"

    key: Mapped[str] = mapped_column(
        String, index=True
    )
    value: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String)
    confidence: Mapped[float] = mapped_column(
        Float, default=0.5
    )


class Document(RecordMixin, Base):
    __tablename__ = "documents"

    title: Mapped[str] = mapped_column(String)
    path: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(
        Text, default=""
    )


class ChangeHistory(Base):
    __tablename__ = "change_history"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=new_id,
    )

    entity_type: Mapped[str] = mapped_column(
        String, index=True
    )

    entity_id: Mapped[str] = mapped_column(
        String, index=True
    )

    version: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String)
    snapshot: Mapped[dict] = mapped_column(JSON)

    source: Mapped[str] = mapped_column(
        String, default="user"
    )

    created_at: Mapped[str] = mapped_column(
        String, default=utc_now
    )