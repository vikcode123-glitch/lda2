# Lumi M4 — Streaming, jobs, reminders and uploads

Apply this after M1–M3 from the backend project root, with frontend and backend stopped.
The installer previews changes by default. Add --apply to install. Existing files
are backed up. No new npm or Python packages needed.

## Run
Backend: python -m scripts.assistant_cli serve
Frontend: cd frontend; npm run dev
Connect via the existing local API token. No keys in frontend source.

## Chat
Create a new conversation; send a normal prompt, then one with Hindi, emojis and symbols.
Open another conversation or stop the backend mid-stream. Partial text remains labelled
dropped in the current UI session; the server may continue working. Reopen the conversation
and refresh checkpoint history. No automatic replay of messages. Resume is available only
when server can_resume is true. Retry populates the composer, not automatic execution.
Continue from here sends a fresh reviewed prompt; it cannot recover unseen token bytes.
Stop calls the server cancellation endpoint and is cooperative: a provider call already
in flight may finish before the next cancellation checkpoint. Approve/Reject, then
Resume checkpoint. Chat history is durable on backend; incomplete UI-only text is
in memory until disconnect/reload (not persisted). Tool progress contains no fabricated
token counts; per-message usage/model attempts depend on backend availability and M5.
SafeText renders headings/lists/tables/bold/code as React text, no remote images or HTML.
The subset is not a complete Markdown parser.

## Jobs
Jobs lists the existing /api/jobs/ response, grouping/filtering actual statuses.
Poll every 2 seconds when running, otherwise 15, and clean up timer on unmount.
Use the existing demo job (POST /api/jobs/ with name demo and payload {"steps":10})
and failing job to check progress, cancellation, retries and failure display.
Priority, attempts and retry time display when returned by backend. Existing job
repository source was not supplied; UI cannot add real priority scheduling,
pause/resume, manual retry or dead-letter transitions to the existing worker safely.
Don't present unknown data as real values. Existing worker retains its own retry policy.

## Reminders
Open Reminders, create "Study Python" due in two minutes, select missed policy.
Check notification when due. Reminders and briefings remain in reminders.db.
Daily briefing repeats daily. Editing an active reminder creates a replacement
schedule and cancels the previous one in the same transaction, preserving history and
preventing repeated delivery. The old ID and new ID are linked in history.
Calendar-linked reminders are edited via their underlying event. This does not
expand M3 recurring calendar events into separate reminders.
To test missed work, schedule two short reminders, one coalesce and one skip. Stop the
backend, wait past due times by more than 60 seconds, restart and inspect history.
No popup is delivered while the backend is off; when connected, a banner and
notification list show delivered unread items. No OS notification service is added.

## Uploads
Create a permitted read/write workspace folder using M3 Files, then select it.
Choose a TXT, MD, CSV, JSON, PDF, XLSX or DOCX of up to 20 MiB. Types checked by
extension, not proof of file content. Upload uses 256 KiB chunks, server-confirmed
offset, SHA-256 and persistent SQLite staging. Pause stops future bytes, resume
requires reselecting exactly the same file; cancel deletes staged chunks. If a tab
closes mid-request, server state remains authoritative; refresh list and resume.
Final publish verifies full checksum, uses a UUID-prefixed filename to avoid overwrite,
and requires a filesystem supporting hard links (e.g. NTFS). Upload publication is
atomic and cannot be cancelled after it has committed. No automatic RAG indexing or
parser execution; knowledge refresh/import jobs need a separate integration.
Folder permissions are checked for each chunk and final publication.
Pending uploads limited to 100 MiB; cancelled/completed chunks removed logically from
SQLite; physical file size may not shrink immediately.

## Tests
python -m unittest discover -s tests -p "test_ui*.py" -v
cd frontend; npm run build; npm run lint; npm test

## Concepts
WebSocket streams; useRef retains socket and buffered state; useEffect cleanup closes
socket/timer; RTK Query handles API reads and invalidation; AbortController interrupts
the browser request, persistent server pause/cancel controls the actual upload.
