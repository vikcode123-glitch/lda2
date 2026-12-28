# Milestone 7 — Assistants, Runs and Memory

## Setup

Stop the server and Vite. From project root, after applying M6:

```powershell
python apply_lumi_m7.py
python apply_lumi_m7.py --apply
python -m unittest discover -s tests -p "test_ui_assistants.py" -v
python -m unittest discover -s tests -p "test_ui_*.py" -v
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
cd frontend
npm run build
npm run dev
```

No additional pip or npm libraries. Reuses the existing Gemini/Claude gateway, model usage tracker, local API authentication, workspace permissions and SQLite. Keep prior env config. One backend process.

## Meeting assistant

Create a fictional transcript:

```powershell
New-Item -ItemType Directory -Force workspace/knowledge/demo | Out-Null
@'
Ahmed: Complete the presentation by Friday.
Omar: I will review the budget.
Ahmed: Decision: use the revised budget.
'@ | Set-Content -Encoding utf8 workspace/knowledge/demo/meeting.txt
```

Grant read access in Files. Open Assistants -> Meeting assistant. Select the transcript from the allowed folder picker. Confirm provider use, Generate. The model returns structured JSON validated by Pydantic. Quotes for actions must exist verbatim in the transcript; speaker labels and turn counts are extracted locally. Generated summaries, decisions and owners still require human review. Create tasks by explicit user click (stable request UUID prevents duplicate submission). Rerun transcript if needed. Trends display action and decision counts for saved analyses (including reruns; not unique meeting count). Results are hidden when source changes or read access is revoked. Previously generated task records are not automatically deleted.

## Presentation assistant

Enter a brief. The model returns text-only slide data, never executable code. Edit slide title and bullets, Save edits. Preview renders with empty iframe sandbox, referrerPolicy no-referrer, no scripts, no same-origin, no popups, CSP default-src 'none', and escaping of every generated string. Download the same static HTML. No remote resources or arbitrary HTML editing. Use malicious-looking text in a title (e.g. <script>alert(1)</script>) and verify it displays literally and never executes. No new UI libraries.

## Email assistant

Enter email purpose; generate, review/edit draft, copy or save. No send endpoint or button. Provider consent is explicit. Inputs may be sent to provider, masking is best effort. No tool calls are enabled in these dedicated assistants.

## Runs

Send a chat with a task/tool request. Open Runs, inspect real recorded nodes, audit events, duration and cost. Failed calls are labelled; old runs show audit events if node telemetry is missing. Current existing graph remains sequential, and only measured overlapping completed step intervals are labelled as overlapping; no fabricated parallel execution. Resume an interrupted normal chat checkpoint only after outstanding approval decisions. Open conversation link if approvals pending. Replay creates a fresh dry-run preview checkpoint with original prompt and current model/policy, no writes; Branch does the same with edited input. It does not reconstruct a historical checkpoint state, provider/model settings or data snapshot. New runs have lineage; compare captured answer text and step sequences, duration and cost side by side. Select main result stores a preference (does not rewrite chat history). Older pre-M5 runs without tagged input cannot replay automatically; enter branch input. Artifact runs show audit and usage but do not support checkpoint resume/replay.

## Memory management

Existing assistant.db memories table is authoritative. Add two memories with key language (Python and C++). Conflict labels appear; merge into chosen value, or edit/delete a fact. Search active and dropped/merged views. Why do you know this? shows original source and version history plus newly recorded run ID and retrieval events. Use count increments on actual memory-tool retrieval (not model comprehension). Updated policy replaces old memory tools with the same names; remember still requires approval. Deleted and merged-away facts are filtered out of memory reads. Previous turns containing memory calls are omitted from later provider context, but unrelated conversation text, legacy checkpoint records, prior model/provider output, and audit snapshots remain. Soft deletion is not secure erasure. Generic existing memory CRUD/restore still works and can intentionally restore facts; old records may lack detailed provenance. Existing assistant.db migration must be applied.

## Test checklist

- Meeting generated output, exact quote validation, task creation and duplicate click.
- Presentation text escaped, iframe sandbox and CSP, HTML download.
- Email copy/edit only.
- Run timeline and fail labels; replay dry-run should not change tasks/calendar.
- Resume blocked while approval pending; approve or deny then resume.
- Memory version conflicts, merge, dropped view, provenance and tool recall.
- Verify provider generation live using your Gemini or Claude API key.
- Check npm run build and previous features; automated tests mock provider response and do not replace browser/live checks.

## Git

Stage new app, frontend, docs and tests files only. Review git diff. Do not commit tokens, .env, private documents, databases, backup folders or node_modules.
