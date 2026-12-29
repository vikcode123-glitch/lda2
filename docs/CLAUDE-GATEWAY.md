# Lumi — Claude via organization gateway

Your provided example uses the OpenAI Chat Completions protocol at `https://aicp.us.deloitte.com/v1`, with model ID `@anthropic/claude-fable-5`. This is an organization gateway, not the direct Anthropic or OpenAI model endpoint. The upgrade adds a separate provider called **Claude / Deloitte gateway**, using LangChain's ChatOpenAI adapter to retain LangGraph message and tool-call compatibility. Existing Gemini and direct Anthropic options remain unchanged.

## Install (Windows PowerShell)

Stop both backend and frontend. Place apply_claude_gateway.py in the Lumi root (D:\padhai\lda) alongside app/, frontend/ and scripts/. Activate your existing venv.

    python apply_claude_gateway.py
    python apply_claude_gateway.py --apply
    python -m pip install langchain-openai
    python -m pip check

Add langchain-openai to your backend requirements.txt if missing, matching the version resolved by your existing dependency set. If pip reports a LangChain dependency conflict, do not force upgrades of all packages; inspect your installed versions (python -m pip show langchain-core langchain-openai). Existing environment versions are not available here. No new npm packages.

## Key configuration

In the backend root .env file, set:

    CLAUDE_GATEWAY_API_KEY=your_organization_gateway_key

The standalone sample used ANTHROPIC_API_KEY, but Lumi uses a separate key name so the same corporate key cannot accidentally be sent to the direct Anthropic or OpenAI endpoint. Move the corporate key to CLAUDE_GATEWAY_API_KEY if you previously put it under ANTHROPIC_API_KEY in this project's .env. Keep any genuine direct-provider keys separate. Do not share or commit keys. Leave the old LLM_PROVIDER value unchanged; the new provider is selected from the model catalog, not from the legacy gateway setting.

The adapter has a fixed HTTPS base URL copied from your sample and no user-provided host override. No external API call was made during installation. Only use the gateway from an authorized company network/account and with data your organization permits. Model prompts and tool schemas may leave your computer; best-effort masking is not complete protection. Avoid configuring a public-provider fallback when corporate data must stay with the approved gateway.

## Start and select the model

    python -m scripts.start_lumi --build

Open http://127.0.0.1:8000. In another terminal retrieve the local Lumi access token:

    python -m scripts.assistant_cli token

Connect to Lumi, open Models, select Claude / Deloitte gateway, keep the suggested model ID @anthropic/claude-fable-5, leave pricing and context window blank unless your account provides values, Save model, Test model, select it as Default, then Save selection. A new chat thread/run will use that selection; existing runs can retain their pinned model selection. Start without fallback for easy diagnosis.

The catalog accepts gateway-shaped Claude model IDs, but only models authorized for your key can work. The model names and endpoint are based on your screenshot, not independently verified against a live corporate service.

## Verify

Offline automated tests (no real key or network):

    python -m unittest discover -s tests -p "test_claude_gateway.py" -v
    python -m unittest discover -s tests -p "test_ui_models.py" -v

Optional live test with two synthetic requests, tracked in Lumi usage:

    python -m scripts.check_claude_gateway --consent

This tests text and structured function calling separately, without executing any requested tool. It requires a valid gateway key, network access, and available model calls within your configured budget. A successful text response does not guarantee tool calling. The adapter deliberately uses non-streaming Chat Completions to match the supplied example, so Lumi displays the answer once the provider completes rather than token-by-token. Tool and approval events still use the existing WebSocket flow. If the gateway lacks standard OpenAI tools support, agent tool calls will not work until the gateway supports it.

In Lumi, start a new chat: "Hello, introduce yourself briefly." Then ask "Create a task named Gateway smoke test with high priority." Verify tool_requested, approve and resume, and inspect Tasks. Test rejection separately. Test a synthetic knowledge question using permitted documents. Check model attempts in Usage for provider claude_gateway, model ID and token counts when supplied. Unknown prices remain unknown. This also routes legacy workflow drafting and live evaluation through the selected model catalog (rather than always invoking the old provider).

## Troubleshooting

- Missing provider API key: set CLAUDE_GATEWAY_API_KEY in the backend root .env (or environment), not the frontend.
- Provider SDK not installed: install langchain-openai into the same Python interpreter used for Lumi.
- HTTP 401/403: check the organization key, permissions and required corporate access.
- HTTP 404: verify the supplied model ID and gateway address with your organization.
- HTTP 400 on tools: the gateway may not implement the standard tool-calling interface for that model; test another authorized model or ask your gateway administrator.
- Model test completes but chats use Gemini: select the new provider as default and start a new thread, without a fallback; rebuild frontend if provider option is missing.
- Errors display classification and status rather than raw exception/request data.

The project still uses SQLite, approval checks, LangGraph, model usage limits, and the existing privacy path. This adapter does not test actual provider availability, tool support, quota or cost by itself. No migration or database reset is required.
