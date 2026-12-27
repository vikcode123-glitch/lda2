# Backend frontend-readiness extension (0.10.2)

Prerequisite: the previously installed essential M1–M10 upgrade and M4 reminder extension (0.10.1).
Stop the server and finish or reject pending approvals before updating. Back up your data as usual.
No new packages, no changes to the existing assistant.db migration schema, no API-key changes.

## Install (PowerShell, project root)

```powershell
cd D:\padhai\lda
.\.venv\Scripts\Activate.ps1
python apply_frontend_ready.py
python apply_frontend_ready.py --apply
python -m unittest discover -s tests -p "test_m10_frontend*.py" -v
python -m unittest discover -s tests -p "test_m10_*.py" -v
```

The first installer command previews changes. The second creates source backups under
`.frontend_backup/` and applies only matching patches. If a file differs from the previous
installer baseline, the script stops before writing any files. Do not force the patch;
share the error and affected source file for a safe merge.

## New API contract (local authenticated API)

Use the existing local token via `X-Assistant-Token` in HTTP requests.
From an allowed frontend origin (localhost:5173), WebSocket subprotocols are
`["assistant.v1", token]`. Keep the token local and never commit it to Git.
The existing `/ws/chat/{thread_id}` protocol and existing APIs still work.

| Method | Path | Purpose |
|---|---|---|
| POST | /api/threads | Create thread; JSON {"title":"New conversation"} |
| GET | /api/threads?archived=false&limit=100&offset=0 | List conversations |
| GET | /api/threads/{id} | Details, active run, pending approvals, can_send, can_resume |
| GET | /api/threads/{id}/messages?limit=100&offset=0 | Latest page of user and assistant messages in chronological order |
| PATCH | /api/threads/{id} | Rename; JSON {"title":"New title"} |
| POST | /api/threads/{id}/archive | Hide a finished conversation without destroying history |
| POST | /api/threads/{id}/restore | Restore archived conversation |
| POST | /api/threads/{id}/cancel | Stop a run; JSON {"run_id":"current-id"} (or {} for queued run) |
| GET | /api/dashboard/overview | Tasks, events today, notes, jobs, reminders, unread notifications, approvals and conversations |
| POST | /api/assistant/resume/{id} | Existing resume API; after approvals are decided or interrupted run is recovered |

The frontend should check status before sending again. On reconnect, request thread status
and messages. If can_resume is true, resume the existing checkpoint instead of submitting
the same message again. While a chat is running, use a separate HTTP request for cancellation.
When status is cancel_requested, poll until the run stops. Archive is blocked while the
conversation is active or paused. A new thread ID isolates each conversation; reusing the
same ID preserves memory. Previews are excluded from the thread list.

## Live smoke checks (after automated tests)

Start the backend with `python -m scripts.assistant_cli serve`.
Open http://127.0.0.1:8000/docs (OpenAPI version should be 0.10.2).
In a second PowerShell terminal:

```powershell
cd D:\padhai\lda
.\.venv\Scripts\Activate.ps1
$token = (python -m scripts.assistant_cli token | Select-Object -Last 1).Trim()
$h = @{"X-Assistant-Token" = $token}
$base = "http://127.0.0.1:8000"
Invoke-RestMethod "$base/health"
$t = Invoke-RestMethod "$base/api/threads" -Method Post -Headers $h -ContentType "application/json" -Body '{"title":"Frontend smoke test"}'
$id = $t.id
$id
Invoke-RestMethod "$base/api/threads" -Headers $h
Invoke-RestMethod "$base/api/dashboard/overview" -Headers $h
```

Run `python -m scripts.chat_client` using the printed thread ID. Send a normal question,
then ask a follow-up that requires memory. Close and reopen the client with this same ID.
Check `Invoke-RestMethod "$base/api/threads/$id/messages" -Headers $h` and
`Invoke-RestMethod "$base/api/threads/$id" -Headers $h`.
Restart the server to confirm history persists.

Ask the assistant to create a test task or reminder. The approval must be pending.
Before deciding, use a separate terminal (with the variables above):

```powershell
$s = Invoke-RestMethod "$base/api/threads/$id" -Headers $h
Invoke-RestMethod "$base/api/threads/$id/cancel" -Method Post -Headers $h -ContentType "application/json" -Body (@{run_id=$s.run_id} | ConvertTo-Json)
Invoke-RestMethod "$base/api/threads/$id" -Headers $h
```

Expect no new task/reminder from this cancelled request. Confirm new chat messages are accepted.
Repeat a normal approval and resume separately; verify the write occurs exactly once.
For an active model response cancellation, send the same cancel request from the second
terminal while the CLI is generating. Confirm the final status is cancelled if the run had
not already finished.

## Boundaries

- This is a single-user local backend. Run one Uvicorn worker.
- Cancellation is cooperative: it prevents new tool actions after cancellation is observed,
  revokes unused approvals and suppresses further output; a request already sent to the
  model or a tool already executing cannot reliably be aborted or rolled back.
- On disconnect, the backend may finish the current graph run. The saved transcript/status
  is recoverable; individual lost streaming chunks are not replayed.
- Conversations are read from existing LangGraph checkpoints, not duplicated in assistant.db.
  Metadata and stop requests are stored in operations.db. Older M10 run history is imported
  automatically. Older checkpoint-only conversations can be reopened by their known thread ID.
- The dashboard returns null and a warning when a legacy table/column is unavailable.
  The reminder scheduler persists notifications; desktop popups require the frontend.
- The extension does not add every optional long-term milestone feature or modify the LLM gateway.

## Git

Add `.frontend_backup/` to .gitignore; ensure .env, data/ and API tokens are ignored.
Review `git status` and `git diff` before committing.
