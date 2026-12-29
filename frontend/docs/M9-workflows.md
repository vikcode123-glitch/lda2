# Milestone 9 — Unified entry point and workflow builder

## Install

Run from the project root after M8; stop backend and frontend first. Preview is the default and the installer checks all patches before writing. Original modified files are backed up to .lumi_m9_backup; don't commit that folder.

```powershell
cd D:\padhai\lda
.\.venv\Scripts\Activate.ps1
python apply_lumi_m9.py
python apply_lumi_m9.py --apply
python -m unittest discover -s tests -p "test_ui_workflows.py" -v
python -m unittest discover -s tests -p "test_ui_*.py" -v
python -m unittest discover -s tests -p "test_m10_core.py" -v
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal, cd frontend; npm run build; npm run test; npm run dev. No new packages. The graph canvas uses ordinary React buttons, drag/drop and SVG connections; React Flow is optional per the specification and is not needed. Existing Vite setup and local assets/tokens are reused. The new tables are created on demand in operations.db; no new Alembic migration for assistant.db.

## Unified entry point

Open Chat and choose/create a conversation. Type "Show my tasks and calendar". The UI obtains a routing preview from the local backend. It explains a keyword match, saved correction or manual selection. General conversation is the fallback. Explicit unsupported sending/shell requests show None fits; rewrite as a draft request or explanation. No tool is executed during routing. The router's unsupported-intent recognition is rule-based, not exhaustive. Existing policy remains the real security boundary. The streamed run reports the actual assistant and the saved run details show the actual reason. Wrong assistant saves an exact normalized-query correction, not learned global behavior. Manual selection overrides the automatic choice. Custom and enabled local folder plugin assistants are exposed in the same selector.

## Assistant/plugin/tool permissions

Open Permissions (Automation sidebar). Create a custom assistant by selecting supported read-only tools. Custom names cannot use the reserved plugin- prefix. Register a disabled plugin with an existing workspace-readable folder, enable it, open Chat and select the plugin. It can list/read files only, inside its own folder and still subject to global workspace and actor policy. Disabling a registered tool takes effect at the backend's M8 policy boundary, including already-approved but not-yet-claimed actions; an in-flight action cannot be undone by a switch. Re-enabling never overrides an M8 blocked rule. The local tool schema registry exposes argument configuration and controls. No remote third-party plugin SDK, remote arbitrary endpoint, API key management or external email connector is provided; this is a local adapter implementation, not a generic external plugin runtime.

## Builder: a first workflow

Open Workflows. New contains Trigger -> End. Add Assistant, select it and edit its configuration. Example:

```json
{"assistant":"tasks","tool":"create_task","args":{"title":"M9 demo","priority":"high"}}
```

Click Apply configuration. Disconnect the direct Start -> End connection. Select Start in "Connect from", pick Assistant in To, click Connect. Select Assistant and connect to End. Alternatively drag the output button onto the destination. Validation errors are tied to step IDs, and nodes with errors are outlined. Save a version. Use inputs {} and Simulate: no tool is invoked and no approval is generated. Run saved version: inspect History, Review the pending action, decide, then Resume workflow. Check Tasks for the created task. Approvals remain per action, including loops. Saved versions are immutable; compare two versions side by side and restore a previous definition as a new version. UI Undo/Redo uses a bounded stack of snapshots and only affects the current draft. Saving is separate from undo. The editor uses JSON configurations rather than separate form designers for every tool; inspect the backend argument schemas in the selected step.

Node config examples:

- Trigger and End: {}
- Variable: {"name":"topic","value":"Python"}; exact references such as "$vars.topic" or "$input.title" are resolved as values, never evaluated as code.
- Assistant: {"assistant":"tasks","tool":"create_task","args":{"title":"$vars.topic"}}. This is a deterministic assistant-scoped tool call; it is not a second free-form LLM chat.
- Condition: {"left":"$vars.topic","equals":"Python"}. Connect one true and one false edge.
- Loop: {"assistant":"tasks","tool":"create_task","args":{"title":"Repeated task"},"count":2}. Bounded repeated tool step, 1–5 iterations; arbitrary graph cycles are rejected. "$iteration" is an available value. Duplicate task detection remains in TaskService.
- Approval: {"message":"Continue the workflow?"}. Explicit approval gate; following write tools still require their own approvals.
- Sub-workflow: {"workflow_id":"<saved ID from the list/history>","version":1}. Pinned version, bounded nesting; separate local variables inside child, return value exposed as "$results.<node-id>.result.variables.<name>". Parent input passed through. 
- Tool results: "$results.<node-id>.result.<field>" if the tool returns that field. Actual output is validated while running.

The backend verifies DAG reachability, edge counts and branches, tool scope, duplicate IDs, cycle detection, bounded sub-workflows, max 100 steps and existing M8 tool-call limit. Preview uses no tool reads or model calls. It evaluates known conditions and shows would-execute/would-require-approval, but leaves tool-result-dependent arguments/branches deferred. A structural preview of a version is required before real execution (not proof of runtime success); all concrete arguments are validated at runtime. An interrupted running workflow is marked interrupted on restart, not retried automatically. Waiting approvals survive restart. One active real run per workflow; repeated start key is idempotent.

## Triggers

Open Workflows > Triggers. Select workflow and pin its version. Save disabled, then enable after successful simulation. Trigger scheduler runs only when backend is running (polls approx. every 5 s); schedules coalesce missed intervals instead of replaying every missed tick. Schedule uses an interval between 10 seconds and a day. File trigger observes one existing readable file's modification timestamp/size; it does not upload file contents or recursively watch folders. Calendar watches the start of one existing base calendar event by event ID; recurring occurrence expansion is not provided. Inbox watches local arrivals recorded through the local test UI/API, not real remote email. Workflow completion watches a completed non-dry graph workflow; self-dependency and completion cycles are blocked. Trigger inputs: {"trigger":{"kind":"...","target":"...","event":"..."}}. Events are deduplicated with durable claims; skipped/failed/uncertain starts are not automatically retried. A workflow waiting for approval can block another trigger start; inspect the last error and run history. Re-enable resets the schedule/watch baseline. For example save/simulate a Trigger -> End workflow, add schedule every 10 seconds, enable and check History after 15–20 seconds, then disable.

## Compensation

On failure, workflow-local variables are cleared by the backend; historical step results remain visible. Actual creation compensation is limited to known local create_task/create_note/create_event tools returning a fresh full record snapshot, version 1, and a creation time after that specific invocation began. A duplicate result, partial or old snapshot, unsupported tool, or changed record is ineligible. The failed run is marked with review_required. In History, type ROLLBACK and choose Compensate eligible records. This is a separate explicit human action, not an AI delete tool; it soft-deletes only the unchanged newly-created record using the existing version-checked repository and records the result. A conflict, uncertain or unsupported compensation is shown honestly and never blindly retried. Arbitrary operations, edits to existing records, reminder scheduling, external calls and previously executed actions without a safe inverse need separate manual review. There is no general cross-tool ACID transaction. Run tests use disposable data and fake tools, including a mocked repository for the compensation contract; verify that real creation tools return full snapshots on your Windows project.

## Verify

- Chat preview, multi-assistant routing, none fits and feedback.
- Custom read-only assistant and plugin folder scope; disable a tool before approving a request and ensure it cannot run.
- Builder keyboard alternative plus drag-to-connect, validate a cycle, undo/redo, save version, compare/restore.
- Simulate a saved version, run, approve and resume, confirm actual tasks.
- Test condition and bounded loop. Reject explicit approval and inspect rollback of local variables.
- Test schedule and file change, local inbox dedup, a base calendar event, and workflow completion.
- Run the earlier M8 safety suite again. Full frontend build, real Gemini/Claude chat, actual repository and live scheduler must be verified locally. In this isolated fixture, backend unit tests exercise policy and workflow logic using test tools and temporary databases; not a deployment test.

Git: review git status/diff and stage app frontend/src frontend/docs tests/test_ui_workflows.py; commit "Complete M9 - Routing and workflows"; push origin main. Do not commit tokens, .env, local SQLite files, or installer backups.
