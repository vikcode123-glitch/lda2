import json
from contextlib import contextmanager
from datetime import datetime, timezone
from threading import Lock
from time import perf_counter
from uuid import UUID, uuid4

from app.core.config import config


class Observability:
    def __init__(self):
        self._lock = Lock()

    def record(
        self,
        run_id: str,
        operation: str,
        status: str,
        duration_ms: float = 0,
        cost: float | None = None,
    ):
        run_id = str(UUID(run_id))

        directory = (
            config.settings.data_dir
            / "observability"
            / run_id
        )

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        event = {
            "run_id": run_id,
            "operation": operation,
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "status": status,
            "duration_ms": round(duration_ms, 2),
            "cost": cost,
        }

        with self._lock:
            with (directory / "events.jsonl").open(
                "a",
                encoding="utf-8",
            ) as file:
                file.write(
                    json.dumps(event) + "\n"
                )

    @contextmanager
    def track(
        self,
        operation: str,
        run_id: str | None = None,
    ):
        run_id = run_id or str(uuid4())
        start = perf_counter()
        status = "completed"

        self.record(
            run_id,
            operation,
            "running",
        )

        try:
            yield run_id

        except BaseException:
            status = "failed"
            raise

        finally:
            duration = (
                perf_counter() - start
            ) * 1000

            self.record(
                run_id=run_id,
                operation=operation,
                status=status,
                duration_ms=duration,
            )


observer = Observability()