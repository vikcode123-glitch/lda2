import argparse

from collections import defaultdict

from sqlalchemy import select

from app.db.database import SessionLocal

from app.db.models import Memory

from app.db.schemas import MemoryCreate

from app.services.record_service import RecordService

from app.agents.memory import normalize_key


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply duplicate cleanup"
    )

    args = parser.parse_args()

    with SessionLocal() as db:

        service = RecordService(
            db,
            Memory,
            MemoryCreate
        )

        records = db.execute(
            select(Memory)
            .where(
                Memory.deleted_at.is_(None)
            )
            .order_by(
                Memory.updated_at.desc(),
                Memory.id.desc()
            )
        ).scalars().all()

        groups = defaultdict(list)

        for record in records:

            try:

                key = normalize_key(
                    record.key
                )

                groups[key].append(record)

            except ValueError:

                print(
                    "Skipped invalid key:",
                    record.id
                )

        duplicates = 0

        for key, group in groups.items():

            if len(group) <= 1:

                continue

            keep = group[0]

            print(f"\nDuplicate key: {key}")

            print(
                "Keep record:",
                keep.id
            )

            for duplicate in group[1:]:

                duplicates += 1

                print(
                    "Soft-delete record:",
                    duplicate.id
                )

                if args.apply:

                    service.delete(
                        duplicate.id,
                        duplicate.version
                    )

        if args.apply:

            db.commit()

            print(
                f"\nCleanup completed: "
                f"{duplicates} duplicate records."
            )

        else:

            print(
                f"\nPreview only: "
                f"{duplicates} duplicate records."
            )

            print("No database changes made.")


if __name__ == "__main__":

    main()