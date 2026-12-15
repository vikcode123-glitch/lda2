from app.db.database import SessionLocal

from app.db.models import (
    Task,
    Note,
    Conversation,
    Message,
)

from app.db.schemas import (
    TaskCreate,
    NoteCreate,
    ConversationCreate,
    MessageCreate,
)

from app.db.repository import Repository


def seed():
    with SessionLocal() as session:
        tasks = Repository(
            session, Task, TaskCreate
        )

        notes = Repository(
            session, Note, NoteCreate
        )

        conversations = Repository(
            session,
            Conversation,
            ConversationCreate,
        )

        messages = Repository(
            session, Message, MessageCreate
        )

        if tasks.list(limit=1):
            print("Seed skipped: tasks already exist")
            return

        tasks.create({
            "title": "Prepare project presentation",
            "description": "Complete slides by Friday",
            "priority": "high",
        }, source="seed")

        tasks.create({
            "title": "Review monthly budget",
            "description": "Check marketing expenses",
        }, source="seed")

        notes.create({
            "title": "Meeting notes",
            "content": (
                "Ahmed will review the budget. "
                "Omar will prepare the presentation."
            ),
        }, source="seed")

        conversation = conversations.create({
            "title": "Project discussion",
        }, source="seed")

        messages.create({
            "conversation_id": conversation.id,
            "role": "user",
            "content": "Remind me about the budget",
        }, source="seed")

        print("Sample data created")


if __name__ == "__main__":
    seed()