import re

from threading import RLock

from sqlalchemy import select

from langchain_core.tools import tool

from app.db.database import SessionLocal

from app.db.models import Memory

from app.db.schemas import MemoryCreate

from app.services.record_service import RecordService


MEMORY_LOCK = RLock()


def normalize_key(key: str):

    key = key.strip().lower()

    key = re.sub(
        r"[^a-z0-9]+",
        "_",
        key
    )

    key = key.strip("_")

    if not key:

        raise ValueError(
            "Memory key cannot be empty."
        )

    return key


def find_active_memories(db, key: str):

    records = db.execute(
        select(Memory).where(
            Memory.deleted_at.is_(None)
        )
    ).scalars().all()

    normalized_key = normalize_key(key)

    matches = []

    for record in records:

        try:

            if normalize_key(
                record.key
            ) == normalized_key:

                matches.append(record)

        except ValueError:

            continue

    return matches


def get_memory_service(db):

    return RecordService(
        db,
        Memory,
        MemoryCreate
    )


@tool
def remember_preference(
    key: str,
    value: str
) -> dict:
    """
    Save or update a user preference.

    Only use this tool when the user explicitly
    asks to remember or change a preference.

    Use consistent keys for the same preference.
    """

    normalized_key = normalize_key(key)

    value = value.strip()

    if not value:

        return {
            "status": "error",
            "message": "Memory value cannot be empty."
        }

    with MEMORY_LOCK:

        with SessionLocal() as db:

            service = get_memory_service(db)

            matches = find_active_memories(
                db,
                normalized_key
            )

            if len(matches) > 1:

                return {
                    "status": "conflict",
                    "message": (
                        "Multiple active memories exist "
                        "for this key. Run memory cleanup."
                    )
                }

            if matches:

                existing = matches[0]

                if existing.value == value:

                    return {
                        "status": "unchanged",
                        "memory": service.get(
                            existing.id
                        )
                    }

                validated = MemoryCreate(
                    key=normalized_key,
                    value=value,
                    source="explicit_user_request",
                    confidence=1.0
                )

                result = service.update(
                    existing.id,
                    validated.model_dump(mode="json"),
                    existing.version
                )

                db.commit()

                return {
                    "status": "updated",
                    "memory": result
                }

            data = MemoryCreate(
                key=normalized_key,
                value=value,
                source="explicit_user_request",
                confidence=1.0
            )

            result = service.create(data)

            db.commit()

            return {
                "status": "created",
                "memory": result
            }


@tool
def recall_preferences() -> dict:
    """Retrieve saved active user preferences."""

    with SessionLocal() as db:

        service = get_memory_service(db)

        return {
            "preferences": service.list(
                limit=100,
                offset=0
            )
        }


@tool
def find_preference(key: str) -> dict:
    """Find an active preference by its normalized key."""

    normalized_key = normalize_key(key)

    with SessionLocal() as db:

        service = get_memory_service(db)

        matches = find_active_memories(
            db,
            normalized_key
        )

        return {
            "key": normalized_key,
            "matches": [
                service.get(record.id)
                for record in matches
            ]
        }


MEMORY_TOOLS = [
    remember_preference,
    recall_preferences,
    find_preference
]