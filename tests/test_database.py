import pytest

from sqlalchemy.orm import Session

from app.core.config import config, Settings
from app.core.exceptions import ConflictError

from app.db.database import Base, build_engine
from app.db.models import Task, Note
from app.db.schemas import TaskCreate, NoteCreate
from app.db.repository import Repository

from app.db.search import (
    create_search_index,
    search,
)

from app.db.retention import cleanup


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(
        config,
        "_settings",
        Settings(data_dir=tmp_path),
    )

    engine = build_engine(
        f"sqlite:///{tmp_path / 'test.db'}"
    )

    Base.metadata.create_all(engine)

    with engine.begin() as connection:
        create_search_index(connection)

    with Session(engine) as session:
        yield session

    engine.dispose()


@pytest.fixture
def repo(db):
    return Repository(db, Task, TaskCreate)


def test_create_task(repo):
    task = repo.create({
        "title": "Test task"
    })

    assert task.id
    assert task.version == 1
    assert task.status == "todo"


def test_get_task(repo):
    task = repo.create({
        "title": "Test task"
    })

    result = repo.get(task.id)

    assert result.title == "Test task"


def test_update_task(repo):
    task = repo.create({
        "title": "Old title"
    })

    updated = repo.update(
        task.id,
        {"title": "New title"},
        expected_version=1,
    )

    assert updated.title == "New title"
    assert updated.version == 2


def test_change_history(repo):
    task = repo.create({
        "title": "Version one"
    })

    repo.update(
        task.id,
        {"title": "Version two"},
        expected_version=1,
    )

    history = repo.history(task.id)

    assert len(history) == 2
    assert history[0].snapshot["title"] == "Version one"


def test_restore(repo):
    task = repo.create({
        "title": "Original"
    })

    repo.update(
        task.id,
        {"title": "Changed"},
        expected_version=1,
    )

    restored = repo.restore(
        task.id,
        version=1,
        expected_version=2,
    )

    assert restored.title == "Original"
    assert restored.version == 3


def test_conflicting_update(repo):
    task = repo.create({
        "title": "Original"
    })

    repo.update(
        task.id,
        {"title": "Writer A"},
        expected_version=1,
    )

    with pytest.raises(ConflictError):
        repo.update(
            task.id,
            {"title": "Writer B"},
            expected_version=1,
        )


def test_merge_independent_changes(repo):
    task = repo.create({
        "title": "Original"
    })

    repo.update(
        task.id,
        {"title": "Updated title"},
        expected_version=1,
    )

    merged = repo.update(
        task.id,
        {"priority": "high"},
        expected_version=1,
    )

    assert merged.title == "Updated title"
    assert merged.priority == "high"
    assert merged.version == 3


def test_soft_delete(repo):
    task = repo.create({
        "title": "Delete me"
    })

    repo.delete(
        task.id,
        expected_version=1,
    )

    assert repo.list() == []


def test_search(db, repo):
    repo.create({
        "title": "Review budget"
    })

    notes = Repository(
        db, Note, NoteCreate
    )

    notes.create({
        "title": "Meeting",
        "content": "Discuss budget",
    })

    results = search(db, "budget")

    assert len(results) == 2


def test_retention_preview(db, repo):
    task = repo.create({
        "title": "Old task"
    })

    repo.delete(
        task.id,
        expected_version=1,
    )

    task.deleted_at = "2020-01-01T00:00:00+00:00"
    db.commit()

    task_id = task.id

    result = cleanup(
        db,
        dry_run=True,
    )

    assert result["tasks"] == 1
    assert db.get(Task, task_id) is not None


def test_retention_cleanup(db, repo):
    task = repo.create({
        "title": "Old task"
    })

    repo.delete(
        task.id,
        expected_version=1,
    )

    task.deleted_at = "2020-01-01T00:00:00+00:00"
    db.commit()

    task_id = task.id

    cleanup(db, dry_run=False)

    assert db.get(Task, task_id) is None
    assert repo.history(task_id) == []