# Lumi M3 — Calendar and Files

Use the M1 + M2 frontend and existing M10 backend. Stop both servers before applying
the patch. Run the installer from the project root. It will preview first, refuse
unexpected files, and back up modified source files when using --apply.
No new npm packages. On Windows, the backend needs Python's IANA time zone
database (tzdata, already required for the existing reminder feature).
If ZoneInfo cannot resolve America/New_York, run python -m pip install tzdata
and keep that dependency in requirements.txt.

## Run and verify

Backend (project root): `python -m scripts.assistant_cli serve`
Frontend: `cd frontend; npm run dev`
Connect with the existing local token. Never put a token or provider key in frontend source.

Backend tests from root: `python -m unittest discover -s tests -p "test_ui_calendar_files.py" -v`.
Frontend: `npm run build`, `npm run lint`, `npm test` inside frontend.

## Calendar

1. Open Calendar; switch between month, week and day. Change week start.
2. Create "Late flight", start 2026-12-28 23:00, end 2026-12-29 02:00, timezone
   Asia/Kolkata, repeat weekly. Navigate to those dates. In Indian local time
   the event spans both dates; other local zones may display it differently.
3. Edit a future occurrence, choose **Only this occurrence**, verify other
   occurrences remain unchanged and the exception appears.
4. Edit again and choose this and following or all. Undo the last successful change.
5. Create overlapping events; look for Clash. An all-day event spanning one date
   starts at midnight and ends at midnight of the next date (exclusive).
6. Add a Monday 09:00 event in America/New_York starting March 2, 2026,
   repeat weekly. Its UTC starts are 14:00 on March 2 and 13:00 on March 9,
   but the original time stays 09:00.
7. Type "next Friday 5pm", click Interpret date, review the result and adjust
   end time before Save. Interpretation never saves an event automatically.

The UI uses local Date and Intl, not a calendar utility library. The backend
stores UTC and original IANA zone/wall-time recurrence metadata separately.
Recurring events expand on demand. Monthly dates clamp to the month end.
On nonexistent DST times, move forward by the gap; on ambiguous times,
choose the earlier occurrence. Overlap is displayed, not blocked on this new
UI endpoint. Existing generic event APIs and reminder/agent integrations
see the anchor record; they do not expand this new series yet.
Date interpretation supports today/tomorrow, next weekday and ISO dates.
It is a deterministic parser, not arbitrary natural language AI.
Undo uses record versions and refuses stale writes. Recurrence and history tables
are created on first use. No existing event table migration is required.

## Files

1. In PowerShell at root:
   `New-Item -ItemType Directory -Force workspace/demo`
   `Set-Content -Encoding utf8 workspace/demo/example.txt "Hello Lumi"`
2. In Files grant workspace/demo read-only; browse and open example.txt.
3. Grant read/write deliberately, and edit the text. Change the same file
   externally, then save from the old editor; a conflict should appear.
4. Try to open a path outside the allowed folders. It must fail with an access error.
5. Remove access; verify it stays blocked even with a broader parent grant.

The server reads the existing workspace_permissions.json, not a separate
permission store. The plural filename is what the original dependency used.
If your project instead uses a singular filename, verify the real existing
permission dependency and align its filename with ui_files.py; do not create
a second independent permissions file. New grants are restricted to workspace,
while previously configured external roots are preserved. Revocation writes
an explicit deny and removes nested grants. The deepest rule wins. File access
is checked at request time; previews support UTF-8 text only, at most 1 MB.
Files already indexed by RAG are not automatically purged. Existing chat and
workflow tools must use the shared permission-aware service; their current code
and the knowledge indexer have not been audited here. Audit and integrate them
before relying on revocation for agent/knowledge access. Not hardened against
concurrent hostile local file-system mutation.

## Learning

React state selects the date and view. The RTK Query cache fetches only the
visible date range and refreshes it after successful changes. React Hook Form
and Zod validate the editor. The backend validates again, expands recurrence,
uses a SQLite transaction for series/anchor/history changes, and detects overlaps.
Path.resolve and Path.is_relative_to prevent traversal outside the authorized
roots. File writes use a SHA-256 version check and atomic replace.
