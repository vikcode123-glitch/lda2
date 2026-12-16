import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.db.database import (
    Base, build_engine, get_db
)
from app.db.search import create_search_index
from app.services.event_bus import event_bus


@pytest.fixture
def client(tmp_path):
    engine = build_engine(
        f"sqlite:///{tmp_path / 'api_test.db'}"
    )

    Base.metadata.create_all(engine)

    with engine.begin() as connection:
        create_search_index(connection)

    def override_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200


def test_create_task(client):
    response = client.post(
        "/api/tasks/",
        json={"title": "Test task"},
    )

    assert response.status_code == 201
    assert response.json()["title"] == "Test task"


def test_duplicate_task(client):
    data = {"title": "Test task"}

    first = client.post(
        "/api/tasks/", json=data
    ).json()

    second = client.post(
        "/api/tasks/", json=data
    ).json()

    assert first["id"] == second["id"]
    assert second["duplicate"] is True


def test_invalid_task(client):
    response = client.post(
        "/api/tasks/",
        json={"title": ""},
    )

    assert response.status_code == 422


def test_missing_task(client):
    response = client.get(
        "/api/tasks/invalid-id"
    )

    assert response.status_code == 404


def test_update_task(client):
    task = client.post(
        "/api/tasks/",
        json={"title": "Old title"},
    ).json()

    response = client.patch(
        f"/api/tasks/{task['id']}",
        json={
            "version": 1,
            "changes": {"title": "New title"},
        },
    )

    assert response.status_code == 200
    assert response.json()["version"] == 2


def test_calendar_conflict(client):
    data = {
        "title": "Meeting",
        "start_time": "2026-12-20T10:00:00Z",
        "end_time": "2026-12-20T12:00:00Z",
    }

    first = client.post(
        "/api/events/", json=data
    )

    second = client.post(
        "/api/events/", json=data
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_search(client):
    client.post(
        "/api/tasks/",
        json={"title": "Review budget"},
    )

    response = client.get(
        "/api/search?q=budget"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_event_hook(client, monkeypatch):
    events = []

    monkeypatch.setitem(
        event_bus.listeners,
        "tasks.created",
        [events.append],
    )

    response = client.post(
        "/api/tasks/",
        json={"title": "Event test"},
    )

    assert response.status_code == 201
    assert len(events) == 1
    assert events[0]["name"] == "tasks.created"