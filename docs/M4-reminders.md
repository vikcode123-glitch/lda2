# M4 scheduled reminders — extension to M10

This fills the remaining essential M4 scheduled-job features without rebuilding M1–M10. It assumes you already installed the earlier `apply_m8_m10.py` upgrade (version 0.10.0). The backend becomes 0.10.1.

## What and why

- One-time reminders: receive a local notification once the requested time is due.
- Recurring reminders: daily, weekly, monthly, at the same wall-clock time in a named timezone.
- Linked calendar reminders: refer to an existing Event and trigger N minutes before its start. Before delivery, the scheduler follows source event edits and cancels if the event is soft-deleted.
- Daily briefing: a scheduled local summary of today's overlapping calendar events and incomplete tasks due today or earlier. No LLM call is necessary.
- Persistent notification inbox: delivered notifications remain there after restart, with read/unread status.
- Recovery: a late reminder is either coalesced into one notification (default, includes number of missed occurrences) or skipped if its latest scheduled time is over 60 seconds late. A retryable processing failure uses 10, 20, 40, and 80 second retry delays and becomes failed after five unsuccessful attempts; manually retry a failed job if appropriate.
- Safety: all AI write tools go through your existing M8 approval flow. Direct authenticated API actions count as explicit user requests. Existing API token continues to protect reminder APIs.

## Setup

Stop the backend, commit your existing work, and run the companion installer from your project root:

```powershell
python apply_reminders.py
python apply_reminders.py --apply
python -m pip install -r requirements-m10.txt
```

The installer backs up modified source files in .reminders_backup before writing. It refuses to change files whose expected patch anchors are missing, so custom changes are not silently discarded. If you copied the files manually, update only the listed blocks of safety_rules.yaml rather than resetting pricing or other custom rules. Add .reminders_backup/ to .gitignore alongside data/, .env, .venv/ and .m10_backup/.

Default timezone is Asia/Kolkata. To override for the current PowerShell session before starting the backend:

```powershell
$env:ASSISTANT_TIMEZONE = "Asia/Kolkata"
```

This is an OS environment variable, not a new Settings field. The tzdata dependency enables IANA timezone support on Windows.

Start the backend:

```powershell
python -m scripts.assistant_cli serve
```

Use a single server worker. The scheduler starts immediately and polls approximately every ten seconds. It runs SQLite operations in a separate thread so the FastAPI event loop stays responsive.

## Database design

A new `data/reminders.db` is created automatically beside assistant.db, operations.db and checkpoints.db. There are three tables:

- scheduled_reminders: schedules, next due times, recurrence, retry state and calendar linkage.
- notifications: delivered notification inbox and read status. A UNIQUE constraint on reminder_id + occurrence protects against duplicate delivery.
- reminder_history: creation, cancellation, rescheduling, skips, delivery and processing retry history.

A transaction inserts the notification and advances the schedule together. No Alembic migration is needed because this is a separate local SQLite store; the existing assistant.db schema is unchanged. The previous M10 backup/restore command already includes .db files in data/, including this new database.

## Quick end-to-end test (PowerShell)

Run in a second terminal while your backend is running.

```powershell
$token = (python -m scripts.assistant_cli token).Trim()
$headers = @{"X-Assistant-Token" = $token}
$base = "http://localhost:8000"
$due = [DateTimeOffset]::UtcNow.AddSeconds(20).ToString("yyyy-MM-dd'T'HH:mm:sszzz")
$body = @{
    title = "Test reminder"
    message = "Your scheduled reminder works"
    due_at = $due
    timezone = "Asia/Kolkata"
    repeat = "once"
} | ConvertTo-Json
$r = Invoke-RestMethod "$base/api/reminders" -Method Post -Headers $headers -ContentType "application/json" -Body $body
$r
Start-Sleep -Seconds 35
Invoke-RestMethod "$base/api/notifications?unread_only=true" -Headers $headers | ConvertTo-Json -Depth 10
Invoke-RestMethod "$base/api/reminders/$($r.id)/history" -Headers $headers
```

Expected: one notification with the test reminder title; schedule status completed. Poll again: the same stored notification is returned, not a duplicate row. Mark it read:

```powershell
$notifications = Invoke-RestMethod "$base/api/notifications?unread_only=true" -Headers $headers
# Inspect and choose the notification id; replace below.
$id = "REPLACE_WITH_NOTIFICATION_ID"
Invoke-RestMethod "$base/api/notifications/$id/read" -Method Post -Headers $headers
```

## API examples

Every API below uses X-Assistant-Token headers, like the existing M10 APIs. Example dates must be replaced with desired future times. ISO timestamps include their UTC offset; the named timezone controls recurrence.

POST /api/reminders (one-time or recurring)

```json
{
  "title": "Weekly progress review",
  "message": "Check open tasks",
  "due_at": "2027-01-04T09:00:00+05:30",
  "timezone": "Asia/Kolkata",
  "repeat": "weekly",
  "missed_policy": "coalesce"
}
```

repeat can be once, daily, weekly or monthly. Monthly means the original day, clamped to the last day of shorter months (Jan 31 -> Feb 28/29 -> Mar 31). Repeats keep the local wall-clock time across daylight-saving changes. A nonexistent DST time moves forward by the gap for that occurrence; an ambiguous repeated time uses the earlier instant. The first supplied instant uses its supplied offset.

POST /api/reminders/calendar

```json
{
  "event_id": "REPLACE_WITH_REAL_EVENT_ID",
  "minutes_before": 10,
  "timezone": "Asia/Kolkata"
}
```

Create or obtain the real calendar event ID from your existing events API. A linked reminder does not create a separate calendar event automatically. While active it tracks event changes; after it fires, a later event edit does not automatically re-arm it. Create another reminder if necessary. Calendar event recurrence/exception generation itself is not implemented by this patch.

POST /api/reminders/daily-briefing

```json
{
  "first_at": "2027-01-01T08:00:00+05:30",
  "timezone": "Asia/Kolkata"
}
```

The daily briefing pulls today’s calendar events and unfinished due/overdue tasks from the actual existing assistant.db. The payload includes counts and up to 20 records of each type. A missed briefing summarizes the actual delivery day. An optional Idempotency-Key header can safeguard direct POST retries; use a distinct key for each intended new schedule.

Other endpoints:
- GET /api/reminders?status=active
- GET /api/reminders/{id}
- POST /api/reminders/{id}/cancel
- POST /api/reminders/{id}/retry (failed schedules only)
- GET /api/reminders/{id}/history
- GET /api/notifications?unread_only=true
- POST /api/notifications/{id}/read

## Chat example

```powershell
python -m scripts.chat_client
```

Try: "Remind me tomorrow at 9 AM Asia/Kolkata to review my tasks", "Remind me every Monday at 9 AM to check progress", "Show my reminders", "Set a daily briefing for tomorrow at 8 AM".

Creating and cancelling reminders via chat requires approval. Use the existing /api/approvals route or assistant_cli commands to approve the actual proposed tool arguments and resume the same thread. Do not approve if the time or timezone is wrong. The supervisor's clock context now includes the configured timezone and current local time. Relative-date interpretation depends on the active LLM and must be verified. Exact ISO dates are kept readable in the existing PII masker for scheduling; they are no longer masked by the numeric pattern, so this is not a policy that hides birth dates or sensitive dates from the model provider.

## Future frontend

Poll GET /api/notifications?unread_only=true every 5–10 seconds while the UI is open. Deduplicate by notification id, render title/message/scheduled_at/triggered_at, and call POST /api/notifications/{id}/read when dismissed. For calendar markings, GET /api/reminders and join event_id with existing Event IDs. Use next_at for due upcoming schedules, and the explicit timezone for local display.

A backend record is not a native desktop notification. Popup/toast rendering and push notifications remain frontend/desktop integration work. When the backend is off, it cannot trigger at the exact due moment; pending reminders are recovered when it restarts according to missed_policy. A sleeping laptop may delay the next poll.

## Verification

```powershell
python -m compileall -q app scripts tests
python -m unittest discover -s tests -p "test_m10_reminders.py"
# Existing M10 + new reminders integration checks:
python -m unittest discover -s tests -p "test_m10_*.py"
```

The existing GitHub Actions pattern automatically includes test_m10_reminders.py. The new tests cover one-time delivery, recurrence, DST gap/fold, coalescing, skipping, idempotency, concurrent ticks, cancellation, calendar reschedule/deletion, daily briefing with a mock adapter, failure retries, UI notification API authentication, marking read, scheduler start/stop, policy/routing, and ISO date handling.

All 20 new tests and 17 prior offline M10 tests passed with the previous generated M10 files, temporary SQLite and stub app config. The full M1–M7 repository/SQLAlchemy/LangGraph is not installed here, so real event/task database queries and live AI chat/approval need your local integration test. This patch uses a standalone persistent scheduled-job queue alongside the existing general M4 job worker (not its unknown internal JobRepository scheduler API). It does not add general arbitrary scheduled workflows, recurring calendar event exceptions or native desktop popups. Audit history is local in reminders.db and standard logs, not a new tamper-evident chain.

## Git

Review the changes before committing:

```powershell
git status
git diff
git add app/reminders app/api/reminders.py app/agents/reminder_tools.py app/operations/policy.py app/operations/supervisor.py app/operations/privacy.py app/main.py tests/test_m10_reminders.py docs/M4-reminders.md requirements-m10.txt safety_rules.yaml .gitignore
git commit -m "Complete essential M4 scheduled reminders and daily briefing"
git push
```

Do not commit data/, .env, credentials, the installer backup directory or private notifications.
