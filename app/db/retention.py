from datetime import datetime, timedelta, timezone

from sqlalchemy import select, delete

from app.db.models import (
    Task,
    Event,
    Note,
    Conversation,
    Message,
    Workflow,
    Memory,
    Document,
    ChangeHistory,
)

from app.db.search import rebuild_index
from app.core.observability import observer


MODELS = [
    Message,
    Conversation,
    Task,
    Event,
    Note,
    Workflow,
    Memory,
    Document,
]


def cleanup(session, days=30, dry_run=True):
    if days < 1:
        raise ValueError("Invalid retention period")

    cutoff = (
        datetime.now(timezone.utc)
        - timedelta(days=days)
    ).isoformat()

    targets = {}

    with observer.track("retention_cleanup"):
        try:
            for model in MODELS:
                ids = session.scalars(
                    select(model.id).where(
                        model.deleted_at.is_not(None),
                        model.deleted_at <= cutoff,
                    )
                ).all()

                targets[model] = set(ids)

            conversation_ids = targets[Conversation]

            if conversation_ids:
                message_ids = session.scalars(
                    select(Message.id).where(
                        Message.conversation_id.in_(
                            conversation_ids
                        )
                    )
                ).all()

                targets[Message].update(message_ids)

            result = {
                model.__tablename__: len(ids)
                for model, ids in targets.items()
            }

            if dry_run:
                session.rollback()
                return result

            for model, ids in targets.items():
                if not ids:
                    continue

                session.execute(
                    delete(ChangeHistory).where(
                        ChangeHistory.entity_type
                        == model.__tablename__,
                        ChangeHistory.entity_id.in_(ids),
                    )
                )

                session.execute(
                    delete(model).where(
                        model.id.in_(ids)
                    )
                )

            rebuild_index(session)

            session.commit()

            return result

        except Exception:
            session.rollback()
            raise