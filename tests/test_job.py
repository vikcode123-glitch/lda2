import pytest

from datetime import timedelta
from sqlalchemy.orm import Session

from app.db.database import Base, build_engine
from app.jobs.models import utc_now
from app.jobs.repository import JobRepository


@pytest.fixture
def repo(tmp_path):
    engine = build_engine(
        f"sqlite:///{tmp_path / 'jobs.db'}"
    )

    Base.metadata.create_all(engine)

    with Session(engine) as db:
        yield JobRepository(db)

    engine.dispose()


def test_create_job(repo):
    job = repo.create("demo", {})

    assert job.status == "pending"
    assert job.progress == 0


def test_claim_job(repo):
    job = repo.create("demo", {})

    claimed = repo.claim_next()

    assert claimed.id == job.id
    assert claimed.status == "running"
    assert claimed.attempts == 1


def test_complete_job(repo):
    job = repo.create("demo", {})

    repo.claim_next()

    repo.complete(job.id, {"success": True})

    repo.db.expire_all()

    assert repo.get(job.id).status == "completed"
    assert repo.get(job.id).progress == 100


def test_retry_job(repo):
    job = repo.create("failing", {})

    repo.claim_next()
    repo.fail(job.id, "Test failure")

    repo.db.expire_all()

    assert repo.get(job.id).status == "pending"
    assert repo.get(job.id).attempts == 1


def test_max_attempts(repo):
    job = repo.create(
        "failing", {}, max_attempts=1
    )

    repo.claim_next()
    repo.fail(job.id, "Test failure")

    repo.db.expire_all()

    assert repo.get(job.id).status == "failed"


def test_cancel_job(repo):
    job = repo.create("demo", {})

    assert repo.cancel(job.id)

    repo.db.expire_all()

    assert repo.get(job.id).status == "cancelled"
    assert repo.claim_next() is None


def test_scheduled_job(repo):
    repo.create(
        "demo",
        {},
        run_at=utc_now() + timedelta(hours=1),
    )

    assert repo.claim_next() is None


def test_recover_job(repo):
    job = repo.create("demo", {})

    repo.claim_next()

    assert repo.recover() == 1
    assert repo.get(job.id).status == "pending"


def test_progress(repo):
    job = repo.create("demo", {})

    repo.claim_next()
    repo.set_progress(job.id, 60)

    repo.db.expire_all()

    assert repo.get(job.id).progress == 60


def test_cancel_running_job(repo):
    job = repo.create("demo", {})

    repo.claim_next()
    repo.cancel(job.id)

    assert not repo.set_progress(job.id, 80)

    repo.complete(job.id, {"success": True})

    repo.db.expire_all()

    assert repo.get(job.id).status == "cancelled"