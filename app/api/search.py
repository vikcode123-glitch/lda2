from fastapi import APIRouter, Depends, Query

from app.db.database import get_db
from app.db.search import search
from app.db.retention import cleanup


router = APIRouter(
    prefix="/api",
    tags=["data-management"],
)


@router.get("/search")
def search_records(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=100),
    db=Depends(get_db),
):
    return search(db, q, limit)


@router.post("/retention/cleanup")
def cleanup_records(
    days: int = Query(30, ge=1),
    dry_run: bool = True,
    db=Depends(get_db),
):
    return cleanup(
        db,
        days=days,
        dry_run=dry_run,
    )