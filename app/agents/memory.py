from langchain_core.tools import tool

from app.db.database import SessionLocal
from app.db.models import Memory
from app.db.schemas import MemoryCreate
from app.services.record_service import RecordService


@tool
def remember_preference(key: str, value: str) -> str:
    """
    Store a user preference explicitly requested
    by the user for future conversations.
    """

    with SessionLocal() as db:

        service = RecordService(
            db,
            Memory,
            MemoryCreate
        )

        data = MemoryCreate(
            key=key,
            value=value,
            source="explicit_user_request",
            confidence=1.0
        )

        service.create(data)

        return f"Remembered: {key} = {value}"


@tool
def recall_preferences() -> list:
    """Retrieve previously stored user preferences."""

    with SessionLocal() as db:

        service = RecordService(
            db,
            Memory,
            MemoryCreate
        )

        return service.list(
            limit=100,
            offset=0
        )


MEMORY_TOOLS = [
    remember_preference,
    recall_preferences
]