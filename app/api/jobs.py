from datetime import datetime, timezone

from fastapi import (
    APIRouter, Depends, HTTPException
)
from pydantic import BaseModel, Field

from app.db.database import get_db
from app.jobs.repository import (
    JobRepository, serialize
)
from app.jobs.handlers import HANDLERS

import asyncio

from fastapi import WebSocket, WebSocketDisconnect
from app.db.database import SessionLocal


router = APIRouter(
    prefix="/api/jobs",
    tags=["jobs"],
)


class JobRequest(BaseModel):
    name: str
    payload: dict = Field(default_factory=dict)
    run_at: datetime | None = None

    max_attempts: int = Field(
        default=3, ge=1, le=5
    )


@router.post("/", status_code=202)
def create_job(
    body: JobRequest,
    db=Depends(get_db),
):
    if body.name not in HANDLERS:
        raise HTTPException(
            status_code=400,
            detail="Unknown job type",
        )

    run_at = body.run_at

    if run_at:
        if run_at.tzinfo is None:
            raise HTTPException(
                status_code=422,
                detail="Timezone is required",
            )

        run_at = run_at.astimezone(
            timezone.utc
        ).replace(tzinfo=None)

    job = JobRepository(db).create(
        name=body.name,
        payload=body.payload,
        run_at=run_at,
        max_attempts=body.max_attempts,
    )

    return serialize(job)


@router.get("/")
def list_jobs(db=Depends(get_db)):
    return [
        serialize(job)
        for job in JobRepository(db).list()
    ]


@router.get("/{job_id}")
def get_job(job_id: str, db=Depends(get_db)):
    job = JobRepository(db).get(job_id)

    if not job:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    return serialize(job)


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str, db=Depends(get_db)):
    repo = JobRepository(db)

    if not repo.get(job_id):
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    if not repo.cancel(job_id):
        raise HTTPException(
            status_code=409,
            detail="Job cannot be cancelled",
        )

    return {"status": "cancelled"}

import asyncio

from fastapi import WebSocket, WebSocketDisconnect
from app.db.database import SessionLocal


def read_job_status(job_id):
    with SessionLocal() as db:
        job = JobRepository(db).get(job_id)

        return serialize(job) if job else None


@router.websocket("/ws/{job_id}")
async def stream_job(
    websocket: WebSocket,
    job_id: str,
):
    await websocket.accept()

    previous = None

    try:
        while True:
            job = await asyncio.to_thread(
                read_job_status, job_id
            )

            if not job:
                await websocket.send_json({
                    "type": "error",
                    "message": "Job not found",
                })

                await websocket.close()
                return

            if job != previous:
                await websocket.send_json(job)
                previous = job

            if job["status"] in {
                "completed", "failed", "cancelled"
            }:
                await websocket.close()
                return

            await asyncio.sleep(0.5)

    except WebSocketDisconnect:
        pass