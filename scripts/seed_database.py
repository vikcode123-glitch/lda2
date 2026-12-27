import json

from pathlib import Path

from sqlalchemy import select

from app.db.database import SessionLocal

from app.db.models import (
    Task,
    Event,
    Note,
    Memory
)

from app.db.schemas import (
    TaskCreate,
    EventCreate,
    NoteCreate,
    MemoryCreate
)

from app.services.task_service import TaskService

from app.services.calendar_service import CalendarService

from app.services.record_service import RecordService


SEED_DIR = Path("seed-data")


def read_seed(filename):

    with (SEED_DIR / filename).open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def exists(db, model, field, value):

    column = getattr(model, field)

    statement = select(model).where(
        column == value
    )

    return db.execute(
        statement
    ).scalars().first() is not None


def seed_records(
    db,
    filename,
    model,
    schema,
    service,
    unique_field
):

    inserted = 0
    skipped = 0

    for item in read_seed(filename):

        if exists(
            db,
            model,
            unique_field,
            item[unique_field]
        ):

            skipped += 1
            continue

        try:

            validated = schema.model_validate(item)

            service.create(validated)

            db.commit()

            inserted += 1

        except Exception as error:

            db.rollback()

            print(
                f"Failed: {item[unique_field]} "
                f"— {error}"
            )

    print(
        f"{filename}: "
        f"Inserted={inserted}, "
        f"Skipped={skipped}"
    )


def main():

    with SessionLocal() as db:

        seed_records(
            db,
            "tasks.json",
            Task,
            TaskCreate,
            TaskService(db),
            "title"
        )

        seed_records(
            db,
            "events.json",
            Event,
            EventCreate,
            CalendarService(db),
            "title"
        )

        seed_records(
            db,
            "notes.json",
            Note,
            NoteCreate,
            RecordService(db, Note, NoteCreate),
            "title"
        )

        seed_records(
            db,
            "memories.json",
            Memory,
            MemoryCreate,
            RecordService(db, Memory, MemoryCreate),
            "key"
        )


if __name__ == "__main__":

    main()