# Lumi frontend milestone 10 — Monitoring, quality and shipping

## What / why / how

- Monitoring: fetch bounded metadata-only run summaries from operations.db. No prompt, thread ID, tool args or response is returned. Detailed private run inspection remains in Runs.
- Costs: usage table token counts and configured estimated USD, 30 days plus current UTC day. Unknown values are not zero; forecasts require at least seven observed complete days and known costs. The historical daily low/high range is a scenario, not a confidence interval. The hypothetical budget is not a spending constraint.
- Quality: offline real routing tests, per-category pass rates and Wilson intervals. Existing retrieval evaluation remains under Quality → Retrieval evaluation and feedback. Optional comparison uses two fixed synthetic extraction prompts via the configured legacy gateway and budget policy, not actual production prompt revisions. It costs up to ten model calls; errors are reported separately. Results do not assert production quality.
- System health: DB reachability, last successful startup/recovery initialization and backup timestamp; interrupted run count. Crash diagnostics off by default, local metadata only (category/count/latest timestamp). No external reporting. Browser error capture limited to connected opt-in session; not an OS crash reporter.
- Shipping: existing FastAPI port 8000 serves built frontend assets and known SPA routes while keeping API token protection. API docs stay available. Dynamic routes are allowlisted. Token is still memory-only. Ctrl+K/Meta+K navigates to pages without executing actions. Native dialog handles focus and Escape; added route splitting and bundle size limits (400 KiB initial, 900 KiB total gzip).
- Backup: offline SQLite snapshot of known DBs only, not files under workspace, keys, config or original attachments. Stop all writers. Copies contain private data and are outside active DB erasure; manually delete/protect old backups. No automatic restore. Verify a COMPLETE marker before manual recovery.

## Install (PowerShell, project root)
Apply after M9. Stop backend and frontend first. Back up or commit current source.
    python apply_lumi_m10.py
    python apply_lumi_m10.py --apply

Copy your supplied Lumi_Assets to frontend/public/Lumi_Assets if not done. Keep tokens.css unchanged. No new Python/npm dependencies beyond previous milestones.
    cd frontend
    npm install
    npx playwright install chromium
    npm run test
    npm run test:e2e
    npm run build
    cd ..
    python -m pytest tests/test_ui_monitoring.py -q
    python -m pytest -q

Start complete application in one terminal:
    python -m scripts.start_lumi --build

Open http://127.0.0.1:8000. Get token from another terminal:
    python -m scripts.assistant_cli token

If already built, use python -m scripts.start_lumi. Dev mode remains two terminals (uvicorn app.main:app --reload and npm run dev). Stop dev processes before shipping.

## Test checklist
1. Connect with wrong then correct token; reload requires reconnecting.
2. Ctrl+K, search Tasks, Enter, create and edit a test task; Notes conflict handling.
3. Chat general, interrupt generation, reconnect; create task via assistant, approve or deny, resume; verify no duplicate.
4. Calendar overlapping event, reminder due while server is running; inspect notification and read status.
5. Index allowed nested files and ask a grounded question; verify citations and no fabricated answer when source absent.
6. Workflow dry-run, approval, failed execution, history; reject unapproved writes.
7. Monitoring ID search, model costs and tool counts; confirm no private payload; forecast unavailable if insufficient data.
8. Quality → Run routing evaluation; review per-category failures; existing retrieval evaluation. Optional paid comparison: python -m scripts.compare_lumi_prompts --consent.
9. Health → crash diagnostics initially off, opt in, review count, clear, turn off. Offline connection warning then reconnect.
10. Stop server, run python -m scripts.backup_lumi, restart, check timestamp. Build, launch on port 8000, deep link /tasks and reload. API unauthenticated data request returns 401. Check light/dark, keyboard focus and reduced motion.
11. npm run test:e2e runs provided mocked connection/notes and monitoring flows; manually verify the other integration flows above with live backend. Do not claim full coverage solely from mocks.

## Git
Review git status and git diff. Stage only intentional source files (app, scripts, tests, frontend/src, frontend/docs, frontend/scripts, frontend/tests, frontend/package.json and lockfile, plus installer if desired). Never commit .env, tokens, data, backups, .lumi_m10_backup, node_modules or dist.
    git add app scripts tests frontend/src frontend/docs frontend/scripts frontend/tests frontend/package.json
    git diff --cached --stat
    git commit -m "Complete Lumi frontend M10 monitoring and shipping"
    git push origin HEAD
