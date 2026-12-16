# Local Desktop Assistant Backend

A local-first AI assistant backend built using Python, FastAPI, SQLite, LangChain and LangGraph.

## Project objective

Provide intelligent assistants for managing tasks, calendars, documents, meetings, emails and reusable workflows while maintaining user privacy and control.

## Prerequisites

- Python 3.12 or later
- Git

## Installation

```powershell
git clone <repository-url>
cd local-desktop-assistant
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

## Run application

```powershell
python -m app.main
```

## Run tests

```powershell
python -m pytest -v
```

## Configuration

Configuration precedence, highest to lowest:

1. Operating system environment variables
2. .env file
3. config.json
4. Default values

Log level and request timeout support runtime reload. Application name and data directory require restarting the application.

## Privacy policy

API keys, databases, logs, workspace documents and local application data must not be committed to Git.

Use the default ignored data directory or choose a directory outside the repository. Never log raw user content or credentials.

## Observability

Execution records are stored locally under the configured data directory in observability/run-id/events.jsonl.

Each record includes a timestamp, operation name, run ID, status, duration and optional cost.

## Milestone 2 — Data Layer

Implemented local SQLite persistence using SQLAlchemy and Alembic.

### Features

- Persistent storage for tasks, events, notes, conversations, messages, workflows, memories and documents.
- Reusable repository with CRUD operations.
- Database schema migrations.
- Record versioning, change history and restoration.
- Optimistic locking and field-level conflict resolution.
- SQLite FTS5 full-text search.
- Soft deletion and retention cleanup with preview.
- Isolated database tests.

### Database setup

```powershell
alembic upgrade head
python -m app.db.seed
```

### Run tests

```powershell
python -m pytest -v
```

See `docs/data_policy.md` for relationship, conflict-resolution and retention rules.

## Milestone 3 — Service Layer and Local API

Implemented a local FastAPI server with reusable business services.

### Features
- REST APIs for application records.
- Task creation, duplicate detection and completion.
- Calendar conflict detection.
- Workspace folder-level read/write permissions.
- Protection against basic path traversal.
- Publish/subscribe event hooks.
- Search, record history and restoration endpoints.
- Global exception handling.
- Automated API and workspace tests.

### Run the application

```bash
alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

API documentation: http://127.0.0.1:8000/docs

### Run tests

```bash
python -m pytest -v
```

### Limitations
Event delivery is currently in-memory. Advanced authorization, durable event delivery, stronger idempotency and comprehensive security controls will be implemented in later milestones.

## Milestone 4 — Streaming and Background Jobs

Implemented asynchronous communication and persistent background execution.

### Features

- WebSocket-based chat streaming.
- SQLite-backed job queue.
- Asyncio background worker.
- Scheduled job execution.
- Job progress tracking.
- Automatic retries with exponential backoff.
- Job cancellation and timeout handling.
- Interrupted job recovery.
- Live job status streaming.
- Terminal-based WebSocket chat client.

### Run the application

```bash
alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Run the chat client

```bash
python scripts/chat_client.py
```

### Run tests

```bash
python -m pytest -v
```

### Limitations

The current implementation supports a single background worker, simulated chat streaming and cooperative cancellation. Interrupted jobs restart from the beginning. Real LLM integration will be introduced in Milestone 5.