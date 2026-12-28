# Lumi M5 — Models, cost and first assistants

Use after M1–M4. Stop backend/frontend; run python apply_lumi_m5.py, then
python apply_lumi_m5.py --apply. The installer rejects unexpected changes,
backs up existing source, and preserves databases and .env.

## Run
Backend: python -m scripts.assistant_cli serve
Frontend: cd frontend; npm run dev
Use the existing access token; do not put provider keys in the frontend.

## Model setup
The "Project default" option calls the original get_model() unchanged, so your
working Gemini configuration remains in use until another model is selected.
No new npm libraries. Explicit provider selections use the existing LangChain
provider SDKs: langchain-google-genai and langchain-anthropic. If a provider's
SDK is missing, install it in the existing venv (review dependency compatibility).
Keys are obtained from environment, existing .env, or settings. No keys returned.
GEMINI_API_KEY / GOOGLE_API_KEY and ANTHROPIC_API_KEY / CLAUDE_API_KEY are accepted.
In Models add the exact model ID your provider account supports.
Optional input/output USD per million tokens, context window and pricing source
are user-provided metadata; the app does not guess current prices.
Click Test model (a real small text request, potentially billable). If
successful, select it as default. A failed test or missing key cannot become
a new default. Legacy option can be restored without a fresh test.
Add and test a second model before adding it as fallback. Use arrows to reorder.
The default and fallback IDs are pinned for a run, including approval resume.
The selected model/policy applies to chat graph calls, not old workflow-draft
or evaluation model calls. A text probe is not proof of tool-call compatibility.
Providers can fail after a test, and cross-provider message/tool formats may differ.
When fallback is configured, token streaming is buffered until a successful
assistant node completes, so a failed partial response is not mixed with the
fallback answer. Other graph events still stream. Without fallback, normal M4
streaming is preserved. The legacy SDK may retry internally; app ledger captures
observable application attempts, not every internal HTTP attempt.

## Assistants and approval
Use Assistants to choose General, Personal, Calendar, Tasks or Automatic routing.
Personal combines existing allowed task, calendar, notes, memory and reminder tools.
The normal safety policy still applies. Test: "Create a high priority task named
Study Python". Approve, then Resume checkpoint. Action cards use actual tool
results, and task update cards compare available before/after SQLite snapshots.
Link to the record only when the backend gives a usable ID or confirms a known
existing record. A duplicate, rejected, failed or dry-run action must not be
presented as a completed mutation. Dry-run uses the existing isolated preview
graph, not a permanent conversation. It may still consume model tokens.

## Cost
Each chat model invocation and live model test reserves the existing daily/run
budget and writes a row to usage and a companion exact-cost ledger.
Cost = (input tokens * input USD/million + output tokens * output USD/million) / 1e6.
Decimal arithmetic and text storage preserve exact precision, including sums.
If any value is unknown, cost is unknown (not zero); known subtotal remains separate.
Legacy usage rows without exact per-attempt metadata are treated as unknown costs;
existing REAL estimated_usd is kept for old alerts/reports only.
Failed attempts may incur charges; only provider invoices can establish actual cost.
Price source/date is user-supplied, not a verified provider tariff; estimates do
not include provider-specific caching, discounts, tiers or taxes.
A newly created user message has a durable run ID for per-turn details; historical
messages before M5 do not get guessed associations. For each turn, all model
attempts, including tool-loop calls and fallback attempts, are grouped together.
User-visible action cards do not fabricate changes when the actual tool result
lacks a record ID or usable fields.

## Testing
python -m unittest discover -s tests -p "test_ui*.py" -v
cd frontend; npm run build; npm run lint; npm test

Manual: test model with missing key; verify previous default remains; test live
Gemini; test Claude when key available; select fallback only after both tests pass.
Use a controlled provider mock or test timeout (do not intentionally exhaust quota)
to check failover: default failed, fallback succeeded, cost unknown for failed attempt.
Test approvals, rejected actions, dry-run, successful linked task, and unsafe
Markdown such as script tags and image links: text is escaped, no remote HTML.
