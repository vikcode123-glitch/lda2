# Local Desktop Assistant (LDA)

A local-first AI-powered personal assistant built using Python, FastAPI, SQLite, LangChain, LangGraph and Claude.

The application enables users to manage tasks, retrieve calendar events, interact with local documents and maintain persistent conversations through natural language.

## Features

- Task and calendar management.
- CRUD operations with record versioning and restoration.
- Workspace access permissions.
- Background job processing.
- WebSocket-based chat communication.
- Claude LLM integration.
- LangChain agents and tool calling.
- Retrieval-Augmented Generation (RAG).
- LangGraph-based agent execution.
- Persistent conversation memory.
- Thread-based conversation isolation.
- Long-term user preference storage.

## Tech Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| Database | SQLite |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Data Validation | Pydantic |
| LLM | Anthropic Claude |
| Agent Framework | LangChain |
| Agent Orchestration | LangGraph |
| Embeddings | Hugging Face Sentence Transformers |
| Vector Store | InMemoryVectorStore |
| Communication | WebSocket |
| Background Processing | asyncio |
| Testing | Pytest |

## Project Architecture

```text
Terminal Chat Client
         |
         v
FastAPI WebSocket
         |
         v
LangGraph Assistant
         |
         +---- LLM Gateway (Claude)
         |
         +---- Tool Execution
         |       |
         |       +---- Task Service
         |       +---- Calendar Service
         |       +---- Knowledge Search
         |       +---- Memory Service
         |
         +---- SQLite Checkpointer
```

The application follows a layered architecture that separates API handling, business logic, database operations and AI execution.

## Project Structure

```text
lda/
├── app/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── services/
│   ├── jobs/
│   ├── llm/
│   │   └── gateway.py
│   ├── agents/
│   │   ├── tools.py
│   │   ├── assistant.py
│   │   ├── graph.py
│   │   └── memory.py
│   ├── knowledge/
│   │   └── rag.py
│   └── main.py
├── data/
├── migrations/
├── scripts/
│   └── chat_client.py
├── workspace/
│   └── knowledge/
├── tests/
├── .env
├── .gitignore
├── alembic.ini
├── requirements.txt
├── workspace_permissions.json
└── README.md
```

## Milestone Implementation

### Milestone 1 — Project Foundation

- Modular project structure.
- Application configuration.
- Structured logging.
- Observability and error handling.
- FastAPI application setup.

### Milestone 2 — Database and Record Management

- SQLite database integration.
- SQLAlchemy ORM models.
- Pydantic schemas and validation.
- Alembic migrations.
- Generic repository pattern.
- CRUD operations.
- Record versioning, history and restoration.

### Milestone 3 — Services and APIs

- Service layer for business logic.
- Task management and duplicate detection.
- Calendar management and conflict detection.
- Workspace permission management.
- Record search.
- Event bus implementation.
- REST API endpoints.

### Milestone 4 — Background Jobs and Communication

- Asynchronous background job worker.
- Persistent job queue.
- Job progress tracking.
- Background job recovery.
- FastAPI lifespan integration.
- WebSocket-based communication.

### Milestone 5 — LLM Gateway and Agents

- Claude integration using ChatAnthropic.
- Centralized LLM gateway.
- LangChain agent using `create_agent()`.
- Tool calling using existing backend services.
- Model call limit middleware in the LangChain agent.
- Tool execution logging.
- AI-powered chat interface.

### Milestone 6 — Knowledge and RAG

- TXT and PDF document loading.
- Recursive text chunking.
- Local embedding generation.
- In-memory vector storage.
- Semantic similarity search.
- Knowledge retrieval tool.
- Document-based answers with source references.

### Milestone 7 — LangGraph and Memory

- Custom LangGraph StateGraph.
- Message-based agent state.
- Assistant and tool execution nodes.
- Conditional routing.
- SQLite-based checkpointing.
- Thread-based conversation persistence.
- Explicit long-term user preference storage.
- Memory retrieval across conversations.

## Installation and Setup

### 1. Create a virtual environment

```bash
python -m venv venv
```

Activate on Windows:

```bash
venv\Scripts\activate
```

Activate on Linux or macOS:

```bash
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Add the following variables to the `.env` file along with existing application configuration:

```env
ANTHROPIC_API_KEY=your_api_key
ANTHROPIC_MODEL=your_claude_model_id
```

### 4. Run database migrations

```bash
alembic upgrade head
```

### 5. Start the backend

```bash
python -m uvicorn app.main:app --reload
```

### 6. Start the chat client

Open another terminal and run:

```bash
python scripts/chat_client.py
```

Enter a thread ID to start or resume a conversation.

## API Endpoints

| Endpoint | Description |
|---|---|
| `/` | Application information |
| `/health` | Application health status |
| `/docs` | Swagger API documentation |
| `/redoc` | ReDoc API documentation |
| `/ws/chat/{thread_id}` | WebSocket chat |

## Available AI Tools

| Tool | Description |
|---|---|
| `create_task` | Creates a new task |
| `list_tasks` | Retrieves existing tasks |
| `list_events` | Retrieves calendar events |
| `search_knowledge` | Searches local documents |
| `remember_preference` | Stores user preferences |
| `recall_preferences` | Retrieves stored preferences |

## Retrieval-Augmented Generation

The RAG pipeline enables the assistant to retrieve relevant information from local documents and generate context-aware responses.

```text
Document Loading
       ↓
Text Chunking
       ↓
Embedding Generation
       ↓
InMemoryVectorStore
       ↓
Similarity Search
       ↓
LLM Response with Sources
```

Supported document formats:

- TXT
- PDF

Documents are stored inside `workspace/knowledge/`.

Embedding model:

```text
sentence-transformers/all-MiniLM-L6-v2
```

Embeddings are generated locally, and retrieved document excerpts are supplied to Claude for answer generation. The in-memory index is rebuilt after application restart.

## LangGraph Execution Flow

```text
START
  ↓
Assistant Node
  ↓
Tool Call Required?
  ├── Yes → ToolNode → Assistant Node
  └── No  → END
```

The assistant node invokes Claude, while conditional edges determine whether tool execution is required. Tool results are returned to the assistant to generate the final response.

## Memory Management

### Short-Term Memory

- Maintains conversation history.
- Uses LangGraph SQLite checkpointing.
- Associates conversations with a thread ID.
- Supports conversation resumption after application restart.

Checkpoint database:

```text
data/checkpoints.db
```

### Long-Term Memory

- Stores explicitly requested user preferences.
- Uses the existing SQLite Memory model.
- Stores preference keys, values, sources and confidence scores.
- Supports memory retrieval across conversation threads.

## Example Usage

### Task Management

```text
You: Create a high-priority task called Prepare presentation.

You: Show my tasks.
```

### Calendar Management

```text
You: Show my calendar events.
```

### Document Retrieval

```text
You: What is the project deadline mentioned in project.txt?
```

### Conversation Memory

```text
Thread ID: thread1

You: My name is Vikrant.

You: What is my name?
```

### Long-Term Memory

```text
Thread ID: thread1

You: Remember that I prefer concise answers.
```

```text
Thread ID: thread2

You: What are my saved preferences?
```

## Testing

Run the existing test suite:

```bash
pytest -v
```

Functional verification includes:

- Database CRUD operations.
- API and background worker execution.
- Claude connectivity and tool calling.
- Document retrieval.
- Conversation persistence.
- Thread isolation.
- Long-term memory retrieval.

## Author

**Vikrant Akarsh Verma**