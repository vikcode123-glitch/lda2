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

## Milestone progress

- [x] M1 — Foundation and Python Core (implementation added; verify tests)
- [ ] M2 — Data Layer
- [ ] M3 — Service Layer and Local API
- [ ] M4 — Streaming and Background Jobs
- [ ] M5 — LLM Gateway and First Agents
- [ ] M6 — Knowledge and RAG
- [ ] M7 — Assistants and Long-Term Memory
- [ ] M8 — Safety, Control and Trust
- [ ] M9 — Multi-Agent and Workflow Creator
- [ ] M10 — Monitoring, Evaluation and Shipping