import asyncio
import logging

from app.db.database import SessionLocal
from app.jobs.repository import JobRepository
from app.jobs.handlers import HANDLERS, JobCancelled


logger = logging.getLogger(__name__)


class JobWorker:
    def __init__(self):
        self.task = None

    async def start(self):
        recovered = await asyncio.to_thread(
            self.recover
        )

        logger.info(
            "Recovered %s interrupted jobs",
            recovered,
        )

        self.task = asyncio.create_task(
            self.run()
        )

    async def stop(self):
        if self.task:
            self.task.cancel()

            try:
                await self.task
            except asyncio.CancelledError:
                pass

            self.task = None

    def recover(self):
        with SessionLocal() as db:
            return JobRepository(db).recover()

    def claim(self):
        with SessionLocal() as db:
            job = JobRepository(db).claim_next()

            if not job:
                return None

            return {
                "id": job.id,
                "name": job.name,
                "payload": job.payload,
            }

    def update_progress(self, job_id, progress):
        with SessionLocal() as db:
            return JobRepository(db).set_progress(
                job_id, progress
            )

    def complete(self, job_id, result):
        with SessionLocal() as db:
            JobRepository(db).complete(
                job_id, result
            )

    def fail(self, job_id, error):
        with SessionLocal() as db:
            JobRepository(db).fail(job_id, error)

    async def execute(self, job):
        job_id = job["id"]

        async def report_progress(progress):
            active = await asyncio.to_thread(
                self.update_progress,
                job_id,
                progress,
            )

            if not active:
                raise JobCancelled()

        try:
            handler = HANDLERS[job["name"]]

            await report_progress(0)

            result = await asyncio.wait_for(
                handler(
                    job["payload"],
                    report_progress,
                ),
                timeout=120,
            )

            await asyncio.to_thread(
                self.complete, job_id, result
            )

        except JobCancelled:
            logger.info("Job cancelled: %s", job_id)

        except asyncio.CancelledError:
            raise

        except Exception as exc:
            await asyncio.to_thread(
                self.fail,
                job_id,
                type(exc).__name__,
            )

    async def run(self):
        while True:
            try:
                job = await asyncio.to_thread(
                    self.claim
                )

                if job:
                    await self.execute(job)
                else:
                    await asyncio.sleep(1)

            except asyncio.CancelledError:
                raise

            except Exception:
                logger.exception("Worker error")
                await asyncio.sleep(2)


job_worker = JobWorker()