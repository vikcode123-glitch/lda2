from sqlalchemy import select, update as sql_update

from app.db.models import (
    ChangeHistory,
    Message,
    Conversation,
    utc_now,
)

from app.core.exceptions import (
    NotFoundError,
    ConflictError,
)

from app.core.observability import observer


SYSTEM_FIELDS = {
    "id",
    "version",
    "created_at",
    "updated_at",
    "deleted_at",
}


def snapshot(record):
    return {
        column.name: getattr(record, column.name)
        for column in record.__table__.columns
    }


class Repository:
    def __init__(self, session, model, schema):
        self.session = session
        self.model = model
        self.schema = schema

    def _history(self, record, action, source):
        self.session.add(
            ChangeHistory(
                entity_type=self.model.__tablename__,
                entity_id=record.id,
                version=record.version,
                action=action,
                snapshot=snapshot(record),
                source=source,
            )
        )

    def _validate_parent(self, data):
        if self.model is Message:
            parent = self.session.get(
                Conversation,
                data["conversation_id"],
            )

            if not parent or parent.deleted_at:
                raise NotFoundError(
                    "Conversation not found"
                )

    def create(self, data, source="user"):
        with observer.track("repository_create"):
            try:
                data = self.schema.model_validate(
                    data
                ).model_dump()

                self._validate_parent(data)

                record = self.model(**data)

                self.session.add(record)
                self.session.flush()

                self._history(
                    record, "create", source
                )

                self.session.commit()

                return record

            except Exception:
                self.session.rollback()
                raise

    def get(self, record_id, include_deleted=False):
        record = self.session.get(
            self.model,
            record_id,
            populate_existing=True,
        )

        if not record:
            raise NotFoundError("Record not found")

        if record.deleted_at and not include_deleted:
            raise NotFoundError("Record deleted")

        if self.model is Message and not include_deleted:
            self._validate_parent(snapshot(record))

        return record

    def list(self, limit=100, offset=0):
        query = select(self.model).where(
            self.model.deleted_at.is_(None)
        )

        if self.model is Message:
            query = query.join(Conversation).where(
                Conversation.deleted_at.is_(None)
            )

        query = query.order_by(
            self.model.created_at,
            self.model.id,
        ).limit(limit).offset(offset)

        return list(self.session.scalars(query))

    def history(self, record_id):
        query = select(ChangeHistory).where(
            ChangeHistory.entity_type
            == self.model.__tablename__,
            ChangeHistory.entity_id == record_id,
        ).order_by(ChangeHistory.version)

        return list(self.session.scalars(query))

    def _apply(
        self,
        record,
        changes,
        action,
        source,
    ):
        current_version = record.version

        result = self.session.execute(
            sql_update(self.model)
            .where(
                self.model.id == record.id,
                self.model.version == current_version,
            )
            .values(
                **changes,
                version=current_version + 1,
                updated_at=utc_now(),
            )
        )

        if result.rowcount != 1:
            raise ConflictError(
                "Record changed concurrently"
            )

        self.session.refresh(record)

        self._history(record, action, source)

        self.session.commit()

        return record

    def update(
        self,
        record_id,
        changes,
        expected_version,
        source="user",
    ):
        with observer.track("repository_update"):
            try:
                record = self.get(record_id)

                allowed = set(
                    self.schema.model_fields
                )

                if not set(changes) <= allowed:
                    raise ValueError(
                        "Invalid update fields"
                    )

                current = snapshot(record)

                if record.version != expected_version:
                    base = next(
                        (
                            item.snapshot
                            for item in self.history(
                                record_id
                            )
                            if item.version
                            == expected_version
                        ),
                        None,
                    )

                    if base is None:
                        raise ConflictError(
                            "Base version unavailable"
                        )

                    for field, value in changes.items():
                        if (
                            current[field] != base[field]
                            and current[field] != value
                        ):
                            raise ConflictError(
                                f"Conflict in {field}"
                            )

                merged = {
                    key: value
                    for key, value in current.items()
                    if key in allowed
                }

                merged.update(changes)

                validated = self.schema.model_validate(
                    merged
                ).model_dump()

                self._validate_parent(validated)

                return self._apply(
                    record,
                    validated,
                    "update",
                    source,
                )

            except Exception:
                self.session.rollback()
                raise

    def delete(
        self,
        record_id,
        expected_version,
        source="user",
    ):
        try:
            record = self.get(record_id)

            if record.version != expected_version:
                raise ConflictError("Version mismatch")

            return self._apply(
                record,
                {"deleted_at": utc_now()},
                "delete",
                source,
            )

        except Exception:
            self.session.rollback()
            raise

    def restore(
        self,
        record_id,
        version,
        expected_version,
        source="user",
    ):
        try:
            record = self.get(
                record_id,
                include_deleted=True,
            )

            if record.version != expected_version:
                raise ConflictError("Version mismatch")

            previous = next(
                (
                    item.snapshot
                    for item in self.history(record_id)
                    if item.version == version
                ),
                None,
            )

            if previous is None:
                raise NotFoundError(
                    "History version not found"
                )

            data = {
                key: value
                for key, value in previous.items()
                if key not in SYSTEM_FIELDS
            }

            data = self.schema.model_validate(
                data
            ).model_dump()

            self._validate_parent(data)

            data["deleted_at"] = previous["deleted_at"]

            return self._apply(
                record,
                data,
                "restore",
                source,
            )

        except Exception:
            self.session.rollback()
            raise