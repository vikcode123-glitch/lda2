from app.db.repository import Repository, snapshot
from app.services.event_bus import event_bus


class RecordService:
    def __init__(self, db, model, schema):
        self.repo = Repository(db, model, schema)
        self.entity = model.__tablename__

    def create(self, data):
        record = self.repo.create(data)

        event_bus.publish(
            f"{self.entity}.created",
            {"id": record.id},
        )

        return snapshot(record)

    def get(self, record_id):
        return snapshot(
            self.repo.get(record_id)
        )

    def list(self, limit=100, offset=0):
        return [
            snapshot(record)
            for record in self.repo.list(
                limit, offset
            )
        ]

    def update(self, record_id, data, version):
        record = self.repo.update(
            record_id,
            data,
            expected_version=version,
        )

        event_bus.publish(
            f"{self.entity}.updated",
            {"id": record_id},
        )

        return snapshot(record)

    def delete(self, record_id, version):
        record = self.repo.delete(
            record_id,
            expected_version=version,
        )

        event_bus.publish(
            f"{self.entity}.deleted",
            {"id": record_id},
        )

        return snapshot(record)

    def history(self, record_id):
        return [
            snapshot(item)
            for item in self.repo.history(record_id)
        ]

    def restore(self, record_id, version, expected):
        record = self.repo.restore(
            record_id,
            version=version,
            expected_version=expected,
        )

        event_bus.publish(
            f"{self.entity}.restored",
            {"id": record_id},
        )

        return snapshot(record)