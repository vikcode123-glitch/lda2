# Lumi — Local Desktop Assistant

A local-first AI-powered productivity assistant that brings conversations, tasks, notes, calendars, reminders, personal knowledge and workflow automation together in a single interface.

Lumi combines a Python/FastAPI backend, a LangGraph agent layer and a React/TypeScript frontend. Application records, conversation history and operational data are stored locally using SQLite. Gemini and Claude provide configurable AI capabilities, while permission checks and explicit approvals give the user control over assistant actions.

> **Project status:** Essential backend and frontend implementation through Milestone 10. Live provider calls, scheduling, full browser tests and production builds should be verified in the target environment before release.

## Table of contents

- [Features](#features)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Running Lumi](#running-lumi)
- [Using the assistant](#using-the-assistant)
- [Knowledge retrieval (RAG)](#knowledge-retrieval-rag)
- [Security and privacy](#security-and-privacy)
- [API reference](#api-reference)
- [Testing and quality](#testing-and-quality)
- [Data storage and backup](#data-storage-and-backup)
- [Troubleshooting](#troubleshooting)

## Features

| Area | Capabilities |
| --- | --- |
| AI chat | Conversation threads, streamed responses, specialist agents, tool-call activity and resume controls |
| Productivity | Create, view, edit and manage tasks, notes and calendar events; record history and conflict handling |
| Reminders | Scheduled reminders, recurrence, due notifications and background processing |
| Workspace | Browse and read permitted files, manage workspace access and prevent access outside allowed roots |
| Knowledge | Recursive document indexing, lexical retrieval, cited excerpts, source inspection and retrieval evaluation |
| Model management | Gemini and Claude configuration, model testing, default selection, fallback and estimated usage costs |
| Agent memory | Persistent conversation checkpoints and explicit assistant memory |
| Trust and safety | Tool permissions, dry-run previews, human approval, rejection and audit history |
| Automation | Workflow validation, versioned definitions, execution, resume, run history and supported triggers |
| Monitoring | Run search, operational metadata, token usage, estimated costs, spending scenarios and system health |
| Quality | Synthetic intent-routing tests, retrieval metrics and optional prompt comparison |
| User interface | Responsive layout, supplied Lumi assets, light/dark themes, keyboard navigation and command palette |
| Operations | Local API authentication, backup utilities and a single-port production launcher |

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, TypeScript, Vite |
| State and data fetching | Redux Toolkit, RTK Query |
| Navigation and forms | React Router, React Hook Form, Zod |
| Styling | SCSS, supplied Lumi design tokens, local SVG assets |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Database | SQLite, SQLAlchemy, Alembic (existing core migrations) |
| AI and orchestration | LangChain, LangGraph, Google Gemini, Anthropic Claude |
| Knowledge retrieval | SQLite FTS5, BM25, SHA-256 change detection |
| Document parsing | pypdf, openpyxl, python-docx, Python standard library |
| Communication | REST APIs, WebSockets |
| Testing | unittest / pytest, Vitest, React Testing Library, Playwright, axe-core |
| Version control | Git, GitHub |

## Architecture

```mermaid
flowchart TD
    UI[React and TypeScript UI] --> API[FastAPI REST and WebSocket endpoints]
    API --> Auth[Local access token and permission checks]
    Auth --> Graph[LangGraph supervisor and specialist agents]
    Auth --> Services[Records, workspace, calendars and background services]
    Graph --> Gateway[LLM gateway and model selection]
    Gateway --> Models[Gemini or Claude]
    Graph --> Policy[Tool policy and approval gate]
    Policy -->|Permitted action| Services
    Policy -->|Search knowledge| RAG[Permission-gated FTS5 retrieval]
    Policy -->|Approval required| Approval[Review, approve or reject]
    Approval -->|Resume| Graph
    Services --> DB[(SQLite records and reminders)]
    RAG --> Index[(SQLite knowledge index)]
    Graph --> Checkpoints[(Conversation checkpoints)]
    API --> Ops[(Runs, usage and audit ledger)]
    Graph --> Ops
    DB --> Scheduler[Job, reminder and workflow schedulers]
```

### Request lifecycle

1. The user sends a message through the chat interface.
2. FastAPI authenticates the local session and passes the request to the agent graph.
3. The supervisor selects an appropriate assistant, such as Tasks, Calendar, Knowledge or General.
4. The assistant retrieves context and calls the configured model when needed.
5. Requested tools are checked against the safety policy and workspace permissions.
6. Actions requiring approval pause until the user approves or rejects them. Approved actions resume from the saved execution state.
7. Results are streamed to the UI, and relevant record changes, conversation state, usage and audit metadata are persisted locally.

## Project structure

The following is a simplified view of the project after applying the backend and frontend milestones. Existing modules and migrations may contain additional files.

```text
lda/
├── app/
│   ├── main.py                  # FastAPI entry point and application lifespan
│   ├── api/                     # REST and WebSocket routers
│   ├── core/                    # Configuration, logging and error handling
│   ├── db/                      # Core database models and repositories
│   ├── services/                # Business logic and workspace services
│   ├── jobs/                    # Background job processing
│   ├── llm/                     # Existing language model gateway
│   ├── agents/                  # LangGraph orchestration and assistant tools
│   ├── knowledge/               # Indexing, retrieval and cited answers
│   ├── reminders/               # Reminder storage, recurrence and scheduler
│   └── operations/              # Policies, runs, usage, memory, workflows
├── frontend/
│   ├── public/
│   │   └── Lumi_Assets/         # Supplied icons, illustrations, brand and tokens
│   ├── src/
│   │   ├── api/                 # Shared RTK Query client and session handling
│   │   ├── app/                 # Application state configuration
│   │   ├── components/          # Shared layout and UI components
│   │   ├── features/            # Feature-specific screens and API slices
│   │   ├── pages/               # Connection, overview and settings
│   │   └── styles/              # Global styles
│   ├── docs/                    # Frontend milestone implementation guides
│   ├── tests/                   # Browser tests
│   └── package.json
├── scripts/
│   ├── assistant_cli.py         # Local operational commands
│   ├── chat_client.py           # Terminal WebSocket client
│   ├── evaluate_assistant.py     # Routing and optional live evaluation
│   ├── compare_lumi_prompts.py   # Optional synthetic prompt comparison
│   ├── backup_lumi.py            # Offline SQLite backup
│   └── start_lumi.py             # Single-port launcher
├── tests/                       # Backend automated tests
├── workspace/                   # User-authorized documents and knowledge
├── data/                        # Runtime SQLite files and private local token
├── safety_rules.yaml            # Tool permissions and model usage limits
├── config.json                  # Non-secret application configuration
├── requirements.txt
├── requirements-m10.txt
└── README.md
```

## Getting started

### Prerequisites

- Python 3.11 or newer (Python 3.12 recommended).
- Node.js 22 and npm, or a compatible version for the project's frontend dependencies.
- Git.
- The existing backend and frontend milestone files.
- Supplied `Lumi_Assets` design assets.
- A Gemini or Anthropic API key for live AI features. Local records and local document retrieval do not require model generation.

All backend commands below run from the **project root**, where `app/`, `scripts/` and `frontend/` are located.

### 1. Set up the Python environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-m10.txt
python -m pip install pypdf openpyxl python-docx
python -m pip check
```

If an existing virtual environment is already working, activate and reuse it rather than creating a new one. The milestone requirements file includes the original `requirements.txt`.

If a selected model's SDK is missing, install the corresponding SDK in the same environment:

```powershell
python -m pip install langchain-google-genai langchain-anthropic
```

Review dependency compatibility with the project's existing LangChain packages.

### 2. Configure the model provider

Create or update the root `.env` file. Keep working settings from the original backend gateway.

For Gemini:

```dotenv
GEMINI_API_KEY=your_gemini_api_key
```

For Claude:

```dotenv
ANTHROPIC_API_KEY=your_anthropic_api_key
```

Only the provider you wish to use needs a key. Add both if you intend to configure and test both. The model catalog also accepts `GOOGLE_API_KEY` and `CLAUDE_API_KEY` aliases.

After connecting the frontend, open **Models**, add a supported provider/model ID, test it, then select it as the default. Optional fallback models must also pass a model test. Model tests consume provider quota. The **Project default** option preserves the original backend gateway configuration.

Never place provider API keys in frontend source code or commit the `.env` file.

### 3. Initialize or update the local database

For a fresh database, or when applying pending core migrations, use the original Alembic setup from the backend milestones:

```powershell
python -m alembic upgrade head
```

Back up existing data before migrations. The additional operational, knowledge and reminder stores initialize their own SQLite tables as needed.

### 4. Install the frontend

Copy the supplied asset directory into:

```text
frontend/public/Lumi_Assets/
├── icons/
├── illustrations/
├── brand/
└── tokens/
    └── tokens.css
```

Keep the original SVG files and design tokens unchanged.

```powershell
cd frontend
npm install
cd ..
```

## Running Lumi

### Option A — Single-port application (recommended for demonstration)

From the project root with the virtual environment active:

```powershell
python -m scripts.start_lumi --build
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)**.

The launcher builds the frontend, checks its bundle size and serves both the React app and API through FastAPI. For subsequent launches with an up-to-date build:

```powershell
python -m scripts.start_lumi
```

### Option B — Development mode

Run the backend and frontend in separate terminals.

**Terminal 1 — Backend, from project root**

```powershell
python -m scripts.assistant_cli serve
```

**Terminal 2 — Frontend**

```powershell
cd frontend
npm run dev
```

Open **[http://127.0.0.1:5173](http://127.0.0.1:5173)**.

Use only one backend worker. Stop the development server before starting the single-port launcher.

### Connect to the backend

In another terminal at the project root, with the virtual environment active:

```powershell
python -m scripts.assistant_cli token
```

Enter the displayed token and the backend address `http://127.0.0.1:8000` in the Lumi connection screen. Keep the token private; it is retained in frontend session memory rather than embedded in the bundle. Reconnect after reloading the page if prompted.

## Using the assistant

Try these example requests after configuring a model:

| Request | Expected behavior |
| --- | --- |
| Hello, what can you help me with? | General assistant responds. |
| Create a high-priority task named Study Python. | Tasks assistant prepares a write for review. |
| Show my pending tasks. | Assistant retrieves existing records. |
| Remind me to review my notes in 10 minutes. | Reminder assistant proposes a scheduled reminder. |
| What is the budget mentioned in my project documents? | Knowledge assistant retrieves permitted sources. |
| Remember that I prefer short responses. | Assistant uses the explicit memory tool, subject to policy. |

When an approval is requested, inspect the proposed action and arguments, choose **Approve** or **Reject**, and resume the run when required. Do not treat a pending approval or dry-run preview as a completed write.

Reminders and workflow triggers require the backend process to remain running. The application is not a native operating-system notification service when the backend is stopped.

Press **Ctrl+K** (or **Cmd+K** on macOS) to navigate via the command palette.

### Terminal chat client

With the backend running:

```powershell
python -m scripts.chat_client
```

Enter a thread ID and a message. To review an outstanding approval from another terminal:

```powershell
python -m scripts.assistant_cli approvals
python -m scripts.assistant_cli decide APPROVAL_ID approve
```

Replace `APPROVAL_ID` with the actual ID after reviewing the action. Then enter `/resume` in the chat client. Use `reject` to refuse an action.

## Knowledge retrieval (RAG)

Lumi retrieves information from user-authorized local documents instead of relying solely on the model's training data.

```mermaid
flowchart LR
    Files[Permitted workspace files] --> Extract[Extract text]
    Extract --> Hash[Hash and split into passages]
    Hash --> FTS[(SQLite FTS5 index)]
    Question[User question] --> Search[BM25 lexical search]
    FTS --> Search
    Search --> Verify[Permission and source verification]
    Verify --> Result[Relevant excerpts and citations]
    Result --> Optional[Optional model-assisted source selection]
```

**Supported formats:** TXT, Markdown, CSV, JSON, text-based PDF, XLSX and DOCX.

To use the knowledge feature:

1. Create or choose a folder such as `workspace/knowledge/` and place documents inside it, including nested subfolders.
2. Grant read access only to the intended folder using the workspace permissions interface.
3. Open **Index** and select the permitted directory.
4. Start or refresh the index.
5. Open **Ask**, submit a question and inspect the supporting passages and citations.

The index uses file hashes to detect changes and skips unchanged content. Local retrieval uses SQLite FTS5/BM25 rather than an external vector database or embeddings. The Ask screen can operate on local excerpts without a model call; optional model-assisted selection and agent chat may send selected context to the configured provider. Unsupported, encrypted or oversized documents may be skipped; scanned PDF OCR is not included.

## Security and privacy

- The server binds to the loopback interface by default. It is intended for one local user, not as an internet-facing multi-user service.
- Protected REST requests require the `X-Assistant-Token` header. Chat WebSockets use authenticated subprotocols.
- Workspace access is restricted to explicitly permitted paths.
- Tool execution is checked against policy; sensitive mutations may require explicit approval.
- Dry-run previews do not execute the proposed writes. They may still consume model tokens.
- Run, usage and audit records provide local traceability. The audit chain is tamper-evident, not a guarantee against a local administrator.
- Monitoring screens expose operational metadata rather than raw prompts, private tool arguments or document text.
- Crash diagnostics are local and opt-in.
- The app stores records locally, but cloud model calls send the relevant request and context to the selected provider. Best-effort PII masking is not a guarantee of anonymization. Avoid sending sensitive information and review the provider's privacy terms.

## API reference

Interactive FastAPI documentation is available while the backend is running:

- Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- OpenAPI schema: [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

Selected endpoints:

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/health` | Backend health |
| WebSocket | `/ws/chat/{thread_id}` | Stream a chat conversation |
| POST | `/api/assistant/chat` | Start assistant request |
| POST | `/api/assistant/resume/{thread_id}` | Resume assistant execution |
| GET | `/api/approvals` | List approvals |
| POST | `/api/approvals/{approval_id}/decision` | Approve or reject an action |
| POST | `/api/ui/knowledge/index` | Start knowledge indexing |
| POST | `/api/ui/knowledge/ask` | Retrieve cited information |
| GET | `/api/ui/automation/workflows` | List saved workflows |
| POST | `/api/ui/automation/workflows/{wid}/run` | Start a workflow |
| GET | `/api/ui/monitoring/runs` | Metadata-only run monitoring |
| GET | `/api/ui/monitoring/usage` | Usage history and cost estimates |
| GET | `/api/ui/monitoring/health` | System health and backup status |

Example authenticated API request in PowerShell (from the project root):

```powershell
$base = "http://127.0.0.1:8000"
$token = (python -m scripts.assistant_cli token).Trim()
$headers = @{"X-Assistant-Token" = $token}

Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/api/monitoring/usage" -Headers $headers
Invoke-RestMethod "$base/api/approvals?status=pending" -Headers $headers
```

Use the live OpenAPI schema as the authoritative reference for complete request and response structures. The Swagger page may not automatically inject the token; PowerShell or an API client can send the header explicitly.

## Testing and quality

### Backend

From the project root:

```powershell
python -m pytest -q
```

Run the UI integration-related backend tests or monitoring tests separately:

```powershell
python -m unittest discover -s tests -p "test_ui*.py" -v
python -m pytest tests/test_ui_monitoring.py -v
```

### Frontend

```powershell
cd frontend
npm run lint
npm run test
npm run build
npx playwright install chromium
npm run test:e2e
cd ..
```

### Assistant evaluation

```powershell
python -m scripts.evaluate_assistant
```

Optional synthetic live model comparison (uses API quota):

```powershell
python -m scripts.compare_lumi_prompts --consent
```

The Quality screen includes routing pass rates and retrieval metrics such as Hit@5 and mean reciprocal rank (MRR). The optional prompt comparison evaluates fixed synthetic prompts, not a comprehensive production benchmark. Cost figures use available token counts and configured prices; they are estimates rather than billing records. Unknown costs are kept separate rather than treated as zero.

### Manual acceptance checklist

- Connect with a valid token and verify an invalid token is rejected.
- Check general chat, thread history and streaming with the configured model.
- Create, edit and complete tasks; test notes and calendar conflict handling.
- Schedule a short reminder and verify it appears while the backend is running.
- Index nested documents, ask a grounded question and inspect citations.
- Approve and reject tool actions, then resume without duplicate writes.
- Preview and execute a workflow; inspect run history and supported triggers.
- Check monitoring, usage, quality and local diagnostics.
- Test keyboard navigation, command palette and both themes.
- Build and launch the complete app on port 8000; refresh a nested UI route.

Automated browser tests use controlled responses for selected flows. Run the manual checks with the actual backend and provider credentials as well.

## Data storage and backup

Runtime data is stored under the configured data directory (default: `data/`).

| Data | Purpose |
| --- | --- |
| `assistant.db` | Core application records and history |
| `operations.db` | Runs, approvals, model usage and audit metadata |
| `checkpoints.db` | Persistent agent graph state |
| `reminders.db` | Reminder definitions and delivery state |
| `ui_knowledge.db` | Indexed document passages and retrieval evaluation |
| `api_token` | Private local access token |

Other runtime files may be created by the application. Do not edit SQLite databases while the server is writing to them.

To make an offline database snapshot, stop the backend and other writers, then run from the project root:

```powershell
python -m scripts.backup_lumi
```

Inspect the backup status in the System Health interface after restarting. The snapshot is written inside the configured data directory's `backups/` folder. It does not replace a separate backup of the original workspace files.

For a separate private backup outside the data directory, use the existing CLI:

```powershell
python -m scripts.assistant_cli backup ../assistant-backup-01
```

Backups contain private application data. Store them securely and do not publish them.

## Troubleshooting

| Issue | Resolution |
| --- | --- |
| Cannot connect to backend | Start the server and verify port 8000 and the `/health` endpoint. |
| HTTP 401 | Obtain the current local token and set the required header or reconnect in Lumi. |
| Missing model key or provider error | Check the backend `.env`, provider SDK, selected model ID and account quota. |
| Awaiting approval | Review the pending approval, make a decision, and resume the run. |
| Reminder does not appear | Check that the backend scheduler is running, the time zone is correct and the reminder was actually saved. |
| Empty or stale knowledge results | Verify the folder permissions, supported file formats and refresh the index. |
| Document parser missing | Install pypdf, openpyxl and python-docx in the Python virtual environment. |
| Missing design assets / build fails | Ensure the complete `Lumi_Assets` directory exists in `frontend/public/` and run `npm install` again. |
| Port already in use | Stop the previous development or production process before relaunching. |

## Repository hygiene

Before pushing, make sure local secrets, private documents and generated files are excluded from Git:

```gitignore
.env
.env.*
!.env.example
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
data/
*.db
*.db-wal
*.db-shm
workspace/
*.log
.lumi_*_backup*/
.m10_backup/
node_modules/
frontend/dist/
frontend/playwright-report/
frontend/test-results/
```

The `workspace/` exclusion protects private user files. If the repository needs demonstration documents, explicitly include only reviewed, fictional sample files in a separate sample directory.

Review the staged changes before any commit; an ignore rule does not remove files that Git already tracks.

## Additional documentation

See `frontend/docs/` for the individual frontend implementation guides and `docs/M8-M10.md` for backend operations, workflow and recovery guidance. The final frontend launch, backup and monitoring instructions are documented in `frontend/docs/M10-shipping.md`.

---

**Lumi — a local-first desktop productivity assistant with AI-powered workflows and user-controlled actions.**
