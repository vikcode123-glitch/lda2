import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    String, Integer, DateTime, JSON, Text
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


def utc_now():
    return datetime.now(timezone.utc).replace(
        tzinfo=None
    )


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    name: Mapped[str] = mapped_column(String)

    payload: Mapped[dict] = mapped_column(
        JSON, default=dict
    )

    status: Mapped[str] = mapped_column(
        String, default="pending", index=True
    )

    progress: Mapped[int] = mapped_column(
        Integer, default=0
    )

    attempts: Mapped[int] = mapped_column(
        Integer, default=0
    )

    max_attempts: Mapped[int] = mapped_column(
        Integer, default=3
    )

    run_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, index=True
    )

    result: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )

    error: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
    )