from datetime import timedelta

from sqlalchemy import select, update

from app.jobs.models import Job, utc_now


def serialize(job):
    return {
        "id": job.id,
        "name": job.name,
        "payload": job.payload,
        "status": job.status,
        "progress": job.progress,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "run_at": job.run_at.isoformat() + "Z",
        "result": job.result,
        "error": job.error,
    }


class JobRepository:
    def __init__(self, db):
        self.db = db

    def create(
        self,
        name,
        payload,
        run_at=None,
        max_attempts=3,
    ):
        job = Job(
            name=name,
            payload=payload,
            run_at=run_at or utc_now(),
            max_attempts=max_attempts,
        )

        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)

        return job

    def get(self, job_id):
        return self.db.get(Job, job_id)

    def list(self):
        return list(
            self.db.scalars(
                select(Job)
                .order_by(Job.created_at.desc())
                .limit(100)
            )
        )

    def claim_next(self):
        job = self.db.scalar(
            select(Job)
            .where(
                Job.status == "pending",
                Job.run_at <= utc_now(),
                Job.attempts < Job.max_attempts,
            )
            .order_by(Job.run_at)
            .limit(1)
        )

        if not job:
            return None

        job.status = "running"
        job.attempts += 1
        job.progress = 0

        self.db.commit()
        self.db.refresh(job)

        return job

    def set_progress(self, job_id, progress):
        result = self.db.execute(
            update(Job)
            .where(
                Job.id == job_id,
                Job.status == "running",
            )
            .values(progress=progress)
        )

        self.db.commit()

        return result.rowcount == 1

    def complete(self, job_id, result):
        self.db.execute(
            update(Job)
            .where(
                Job.id == job_id,
                Job.status == "running",
            )
            .values(
                status="completed",
                progress=100,
                result=result,
                error=None,
            )
        )

        self.db.commit()

    def fail(self, job_id, error):
        job = self.get(job_id)

        if not job or job.status != "running":
            return

        retry = job.attempts < job.max_attempts

        values = {
            "error": error,
            "status": "pending" if retry else "failed",
        }

        if retry:
            values["run_at"] = utc_now() + timedelta(
                seconds=2 ** job.attempts
            )

        self.db.execute(
            update(Job)
            .where(
                Job.id == job_id,
                Job.status == "running",
            )
            .values(**values)
        )

        self.db.commit()

    def cancel(self, job_id):
        result = self.db.execute(
            update(Job)
            .where(
                Job.id == job_id,
                Job.status.in_(["pending", "running"]),
            )
            .values(status="cancelled")
        )

        self.db.commit()

        return result.rowcount == 1

    def recover(self):
        jobs = list(
            self.db.scalars(
                select(Job).where(
                    Job.status == "running"
                )
            )
        )

        for job in jobs:
            job.error = "Interrupted by shutdown"

            if job.attempts < job.max_attempts:
                job.status = "pending"
                job.run_at = utc_now()
                job.progress = 0
            else:
                job.status = "failed"

        self.db.commit()

        return len(jobs)