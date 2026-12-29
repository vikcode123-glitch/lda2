# Milestone 8 — Safety, Control and Trust

## Setup

From project root after M7, stop backend and Vite:

```powershell
python apply_lumi_m8.py
python apply_lumi_m8.py --apply
python -m unittest discover -s tests -p "test_ui_trust.py" -v
python -m unittest discover -s tests -p "test_ui_*.py" -v
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Second terminal: cd frontend; npm run build; npm run dev. No additional dependencies. Uses existing PyYAML and SQLite. The validated safety_rules.yaml reads original M10 rules and adds optional actor_rules and daily_spend_limit_usd. If customized rules contain unsupported names/fields, migration fails closed: review the YAML, do not remove security restrictions to make it work. Single local user, not multi-user RBAC.

## Approval and dry run

Chat: "Create a high priority task named TEST M8". Review proposal, Deny receives initial focus. Deny, then resume and check task not created. Repeat with approval, resume, verify one task. Test expiration by setting timeout to 10 seconds via Rules; existing requests keep the deadline assigned at creation. Wait before deciding or resuming. Expired pending or approved-but-unclaimed actions never execute. Current policy is rechecked before execution. Existing in-flight actions cannot be cancelled by a later rule change.

Enable Dry run in Chat and request another task; inspect action previews and verify no task or approval created. The model still runs, so provider calls may cost money. Dry-run skips all tool invocations (including reads). Replay remains dry-run.

## Rules

Rules page: allow/ask/block, assistant-specific restrictions (only tighten global policy), model-call limits, approval expiry and file-access/spending alerts. Workspace folder configuration links to the existing Files page. Write operations cannot be configured as automatically allowed; permanently prohibited tools and unknown tools always block. Test a sample without executing. For injection scenario use actor email, tool send_email and args containing a sample recipient. Result Block. A malicious transcript/email may still influence model text; this is a policy boundary, not a general prompt-injection detector. Test read_workspace_file from knowledge assistant for denied path. Real blocked plans generate corresponding audit events. Never rely on model claims of completion.

Daily spend limit is optional. When enabled, calls with missing price rates or unknown/in-progress earlier usage are blocked. Stop subsequent calls when estimated cumulative recorded cost reaches limit; this is not a provider-side cap or a guarantee against one-call overshoot. For the legacy gateway, configure a priced catalog model if using the M5 guard. Legacy direct workflow drafting uses legacy configured rates.

## Audit, privacy, data

Audit uses paginated search and the existing generalized windowed list. Verify checks hash links and contents. Does not detect a full malicious rewrite or tail truncation without an external trusted head. Outbound metadata records attempt counts/characters/placeholders, not raw prompts or proof of delivery. Existing masking handles matching email/phone/credential-like strings; not all personal details. Type REVEAL to view a mapped value locally; credential-like strings blocked. Original mappings and previous chat history remain in local SQLite. Alerts cover configured spending and file access thresholds, plus denied workspace file access via policy. Older runs may lack these events.

Export downloads selected database-table JSON (20 MiB limit). Not a complete backup. Excludes raw conversation checkpoint binaries, cached knowledge text/doc metadata, upload chunks, raw redaction mappings, settings, credentials and workspace files. User-provided record content may include secrets. Keep exports private.

## Erasure (only use on disposable data or after backup)

In Privacy, type ERASE exactly and confirm. The app creates a short-lived ticket, without deleting data. Stop every backend process, worker, CLI script or other application that accesses Lumi databases. Run the exact generated command from root in the same virtual environment. The OS lock blocks erasure while a new M8 server is active. Old pre-M8 processes do not use the lock, so ensure they are stopped. CLI consumes ticket and removes only six named application SQLite databases and their sidecars. No arbitrary path deletion. This is irreversible application-data removal, not secure disk erasure. Workspace originals, config, API token, logs, exported copies, backups and provider copies are preserved; remove separately if needed. No automatic database restoration on partial failure. Run alembic upgrade head before restarting. Do not test this against valuable data.

## Verification

Tests include rules, immutable approval constraints, expired and denied actions, forged dry-run payload, recheck after approval, blocked email and outside-folder access, audit tamper detection, redaction reveal, spending guard and offline erase on temp files. Actual browser focus, live model provider calls and full Windows runtime require user testing.
