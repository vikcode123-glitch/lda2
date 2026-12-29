"""Lumi: add organization Claude gateway provider; preview by default."""
import argparse
from pathlib import Path
from datetime import datetime, timezone
import shutil

FILES = {'tests/test_claude_gateway.py': '"""Offline integration checks: no network requests or real '
                                 'credentials."""\n'
                                 'import importlib.util\n'
                                 'import os\n'
                                 'import tempfile\n'
                                 'import unittest\n'
                                 'from pathlib import Path\n'
                                 'from types import SimpleNamespace\n'
                                 'from unittest.mock import Mock, patch\n'
                                 '\n'
                                 'from app.operations import claude_gateway as g, model_runtime as m, store\n'
                                 '\n'
                                 '\n'
                                 'class GatewayTests(unittest.TestCase):\n'
                                 '    def test_exact_model_and_endpoint(self):\n'
                                 '        factory = Mock()\n'
                                 '        module = SimpleNamespace(ChatOpenAI=factory)\n'
                                 '        with patch.dict(os.environ, {g.KEY_NAME: "synthetic-key"}, '
                                 'clear=True), patch.dict("sys.modules", {"langchain_openai": module}):\n'
                                 '            g.build(g.DEFAULT_MODEL, 45)\n'
                                 '        '
                                 'factory.assert_called_once_with(model="@anthropic/claude-fable-5",\n'
                                 '            api_key="synthetic-key", '
                                 'base_url="https://aicp.us.deloitte.com/v1",\n'
                                 '            timeout=45, max_retries=0, use_responses_api=False, '
                                 'streaming=False, disable_streaming=True)\n'
                                 '\n'
                                 '    def test_key_isolation(self):\n'
                                 '        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "direct", '
                                 '"OPENAI_API_KEY": "other"}, clear=True), patch.object(g, "dotenv_values", '
                                 'return_value={}):\n'
                                 '            self.assertEqual(g.credential(), "")\n'
                                 '            with self.assertRaisesRegex(ValueError, '
                                 '"CLAUDE_GATEWAY_API_KEY"):\n'
                                 '                g.build()\n'
                                 '        with patch.dict(os.environ, {g.KEY_NAME:"gateway-only"}, '
                                 'clear=True), patch.object(m,"dotenv_values",return_value={}):\n'
                                 '            self.assertEqual(m.credential("claude_gateway"), '
                                 '"gateway-only")\n'
                                 '            self.assertNotEqual(m.credential("anthropic"), '
                                 '"gateway-only")\n'
                                 '\n'
                                 '    def test_catalog_validation(self):\n'
                                 '        spec = m.ModelSpec(provider="claude_gateway", '
                                 'model=g.DEFAULT_MODEL)\n'
                                 '        self.assertEqual(spec.model, g.DEFAULT_MODEL)\n'
                                 '        for provider, model in [("claude_gateway","claude-direct"), '
                                 '("claude_gateway","https://example.org"),\n'
                                 '                                ("anthropic",g.DEFAULT_MODEL)]:\n'
                                 '            with self.assertRaises(ValueError):\n'
                                 '                m.ModelSpec(provider=provider, model=model)\n'
                                 '\n'
                                 '    def test_catalog_builder_does_not_invoke_legacy(self):\n'
                                 '        factory = Mock(side_effect=AssertionError("Legacy not needed"))\n'
                                 '        spec = {"id":"gateway", "provider":"claude_gateway", '
                                 '"model":g.DEFAULT_MODEL}\n'
                                 '        with patch.object(m,"availability",return_value=None), '
                                 'patch.object(g,"build",return_value="gateway-model") as build:\n'
                                 '            self.assertEqual(m.build(spec,factory), "gateway-model")\n'
                                 '            build.assert_called_once()\n'
                                 '        factory.assert_not_called()\n'
                                 '\n'
                                 '    def test_gateway_run_uses_catalog_policy_and_binding(self):\n'
                                 '        with tempfile.TemporaryDirectory() as temp:\n'
                                 '            '
                                 'cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=Path(temp), '
                                 'request_timeout=30))\n'
                                 '            with '
                                 'patch.object(store,"config",cfg),patch.object(m,"config",cfg),patch.object(m,"availability",return_value=None),patch.object(m.chat_control,"cancelled",return_value=False),patch.object(m.policy,"rules",return_value={"max_daily_model_calls":10,"max_run_model_calls":5,"daily_cost_alert_usd":100}),patch.object(m.ui_safety,"budget"):\n'
                                 '                '
                                 'mid=m.add(m.ModelSpec(provider="claude_gateway",model=g.DEFAULT_MODEL))\n'
                                 '                with store.db() as c:\n'
                                 '                    c.execute("UPDATE ui_models SET '
                                 'test_status=\'completed\' WHERE id=?", (mid,))\n'
                                 '                m.select(mid, [])\n'
                                 '                rid=store.new_run("chat","gateway-test")\n'
                                 '                fake=Mock()\n'
                                 '                '
                                 'reply=SimpleNamespace(usage_metadata={"input_tokens":8,"output_tokens":3},tool_calls=[])\n'
                                 '                fake.bind_tools.return_value.invoke.return_value=reply\n'
                                 '                legacy=Mock(side_effect=AssertionError("Legacy must not be '
                                 'called"))\n'
                                 '                with patch.object(g,"build",return_value=fake):\n'
                                 '                    '
                                 'self.assertIs(m.chat_call(rid,"tasks",[],["test-tool"],legacy),reply)\n'
                                 '                fake.bind_tools.assert_called_once_with(["test-tool"])\n'
                                 '                legacy.assert_not_called()\n'
                                 '                rows=m.report(rid)["attempts"]\n'
                                 '                self.assertEqual(rows[0]["provider"],"claude_gateway")\n'
                                 '                self.assertEqual(rows[0]["model"],g.DEFAULT_MODEL)\n'
                                 '                self.assertEqual(rows[0]["input_tokens"],8)\n'
                                 '                self.assertIsNone(rows[0]["cost"])\n'
                                 '\n'
                                 'if __name__=="__main__": unittest.main()\n',
 'docs/CLAUDE-GATEWAY.md': '# Lumi — Claude via organization gateway\n'
                           '\n'
                           'Your provided example uses the OpenAI Chat Completions protocol at '
                           '`https://aicp.us.deloitte.com/v1`, with model ID `@anthropic/claude-fable-5`. '
                           'This is an organization gateway, not the direct Anthropic or OpenAI model '
                           'endpoint. The upgrade adds a separate provider called **Claude / Deloitte '
                           "gateway**, using LangChain's ChatOpenAI adapter to retain LangGraph message and "
                           'tool-call compatibility. Existing Gemini and direct Anthropic options remain '
                           'unchanged.\n'
                           '\n'
                           '## Install (Windows PowerShell)\n'
                           '\n'
                           'Stop both backend and frontend. Place apply_claude_gateway.py in the Lumi root '
                           '(D:\\padhai\\lda) alongside app/, frontend/ and scripts/. Activate your existing '
                           'venv.\n'
                           '\n'
                           '    python apply_claude_gateway.py\n'
                           '    python apply_claude_gateway.py --apply\n'
                           '    python -m pip install langchain-openai\n'
                           '    python -m pip check\n'
                           '\n'
                           'Add langchain-openai to your backend requirements.txt if missing, matching the '
                           'version resolved by your existing dependency set. If pip reports a LangChain '
                           'dependency conflict, do not force upgrades of all packages; inspect your '
                           'installed versions (python -m pip show langchain-core langchain-openai). '
                           'Existing environment versions are not available here. No new npm packages.\n'
                           '\n'
                           '## Key configuration\n'
                           '\n'
                           'In the backend root .env file, set:\n'
                           '\n'
                           '    CLAUDE_GATEWAY_API_KEY=your_organization_gateway_key\n'
                           '\n'
                           'The standalone sample used ANTHROPIC_API_KEY, but Lumi uses a separate key name '
                           'so the same corporate key cannot accidentally be sent to the direct Anthropic or '
                           'OpenAI endpoint. Move the corporate key to CLAUDE_GATEWAY_API_KEY if you '
                           "previously put it under ANTHROPIC_API_KEY in this project's .env. Keep any "
                           'genuine direct-provider keys separate. Do not share or commit keys. Leave the '
                           'old LLM_PROVIDER value unchanged; the new provider is selected from the model '
                           'catalog, not from the legacy gateway setting.\n'
                           '\n'
                           'The adapter has a fixed HTTPS base URL copied from your sample and no '
                           'user-provided host override. No external API call was made during installation. '
                           'Only use the gateway from an authorized company network/account and with data '
                           'your organization permits. Model prompts and tool schemas may leave your '
                           'computer; best-effort masking is not complete protection. Avoid configuring a '
                           'public-provider fallback when corporate data must stay with the approved '
                           'gateway.\n'
                           '\n'
                           '## Start and select the model\n'
                           '\n'
                           '    python -m scripts.start_lumi --build\n'
                           '\n'
                           'Open http://127.0.0.1:8000. In another terminal retrieve the local Lumi access '
                           'token:\n'
                           '\n'
                           '    python -m scripts.assistant_cli token\n'
                           '\n'
                           'Connect to Lumi, open Models, select Claude / Deloitte gateway, keep the '
                           'suggested model ID @anthropic/claude-fable-5, leave pricing and context window '
                           'blank unless your account provides values, Save model, Test model, select it as '
                           'Default, then Save selection. A new chat thread/run will use that selection; '
                           'existing runs can retain their pinned model selection. Start without fallback '
                           'for easy diagnosis.\n'
                           '\n'
                           'The catalog accepts gateway-shaped Claude model IDs, but only models authorized '
                           'for your key can work. The model names and endpoint are based on your '
                           'screenshot, not independently verified against a live corporate service.\n'
                           '\n'
                           '## Verify\n'
                           '\n'
                           'Offline automated tests (no real key or network):\n'
                           '\n'
                           '    python -m unittest discover -s tests -p "test_claude_gateway.py" -v\n'
                           '    python -m unittest discover -s tests -p "test_ui_models.py" -v\n'
                           '\n'
                           'Optional live test with two synthetic requests, tracked in Lumi usage:\n'
                           '\n'
                           '    python -m scripts.check_claude_gateway --consent\n'
                           '\n'
                           'This tests text and structured function calling separately, without executing '
                           'any requested tool. It requires a valid gateway key, network access, and '
                           'available model calls within your configured budget. A successful text response '
                           'does not guarantee tool calling. The adapter deliberately uses non-streaming '
                           'Chat Completions to match the supplied example, so Lumi displays the answer once '
                           'the provider completes rather than token-by-token. Tool and approval events '
                           'still use the existing WebSocket flow. If the gateway lacks standard OpenAI '
                           'tools support, agent tool calls will not work until the gateway supports it.\n'
                           '\n'
                           'In Lumi, start a new chat: "Hello, introduce yourself briefly." Then ask "Create '
                           'a task named Gateway smoke test with high priority." Verify tool_requested, '
                           'approve and resume, and inspect Tasks. Test rejection separately. Test a '
                           'synthetic knowledge question using permitted documents. Check model attempts in '
                           'Usage for provider claude_gateway, model ID and token counts when supplied. '
                           'Unknown prices remain unknown. This also routes legacy workflow drafting and '
                           'live evaluation through the selected model catalog (rather than always invoking '
                           'the old provider).\n'
                           '\n'
                           '## Troubleshooting\n'
                           '\n'
                           '- Missing provider API key: set CLAUDE_GATEWAY_API_KEY in the backend root .env '
                           '(or environment), not the frontend.\n'
                           '- Provider SDK not installed: install langchain-openai into the same Python '
                           'interpreter used for Lumi.\n'
                           '- HTTP 401/403: check the organization key, permissions and required corporate '
                           'access.\n'
                           '- HTTP 404: verify the supplied model ID and gateway address with your '
                           'organization.\n'
                           '- HTTP 400 on tools: the gateway may not implement the standard tool-calling '
                           'interface for that model; test another authorized model or ask your gateway '
                           'administrator.\n'
                           '- Model test completes but chats use Gemini: select the new provider as default '
                           'and start a new thread, without a fallback; rebuild frontend if provider option '
                           'is missing.\n'
                           '- Errors display classification and status rather than raw exception/request '
                           'data.\n'
                           '\n'
                           'The project still uses SQLite, approval checks, LangGraph, model usage limits, '
                           'and the existing privacy path. This adapter does not test actual provider '
                           'availability, tool support, quota or cost by itself. No migration or database '
                           'reset is required.\n',
 'scripts/check_claude_gateway.py': '"""Opt-in smoke test using synthetic text and a harmless tool schema '
                                    'only."""\n'
                                    'import argparse\n'
                                    'from app.operations import store, model_runtime as m, claude_gateway as '
                                    'gateway\n'
                                    '\n'
                                    'def main():\n'
                                    '    parser = argparse.ArgumentParser(description=__doc__)\n'
                                    '    parser.add_argument("--consent", action="store_true", help="Allow '
                                    'two live gateway requests.")\n'
                                    '    parser.add_argument("--model", default=gateway.DEFAULT_MODEL)\n'
                                    '    args = parser.parse_args()\n'
                                    '    if not args.consent:\n'
                                    '        parser.error("Pass --consent to send two synthetic requests to '
                                    'your organization gateway.")\n'
                                    '    from langchain_core.messages import HumanMessage\n'
                                    '    from langchain_core.tools import tool\n'
                                    '\n'
                                    '    @tool\n'
                                    '    def gateway_echo(value: str) -> str:\n'
                                    '        """Echo a harmless synthetic test value."""\n'
                                    '        return value\n'
                                    '\n'
                                    '    spec = m.ModelSpec(provider="claude_gateway", '
                                    'model=args.model).model_dump()\n'
                                    '    spec["id"] = "claude-gateway-smoke"\n'
                                    '    issue = m.availability(spec)\n'
                                    '    if issue:\n'
                                    '        parser.error(issue)\n'
                                    '    run = store.new_run("model_probe", "", {"model_id": '
                                    'spec["model"]})\n'
                                    '    failed = True\n'
                                    '    try:\n'
                                    '        text = m.attempt(run, "model_probe", spec, '
                                    '[HumanMessage(content="Reply with OK.")],\n'
                                    '                         [], lambda: None, "User-approved synthetic '
                                    'gateway smoke test")\n'
                                    '        text_ok = bool(text.content) and not bool(getattr(text, '
                                    '"tool_calls", []))\n'
                                    '        print("Text response:", "PASS" if text_ok else "FAIL")\n'
                                    '        if not text_ok:\n'
                                    '            return 1\n'
                                    '        response = m.attempt(run, "model_probe", spec,\n'
                                    '                             [HumanMessage(content="Call gateway_echo '
                                    'exactly once with value LUMI_TEST. Do not answer in prose.")],\n'
                                    '                             [gateway_echo], lambda: None, '
                                    '"User-approved synthetic tool call test")\n'
                                    '        calls = getattr(response, "tool_calls", [])\n'
                                    '        valid = len(calls) == 1 and calls[0].get("name") == '
                                    '"gateway_echo" and calls[0].get("args") == {"value": "LUMI_TEST"}\n'
                                    '        print("Tool call:", "PASS" if valid else "FAIL (gateway did not '
                                    'return the expected structured tool call)")\n'
                                    '        failed = not valid\n'
                                    '        return 1 if failed else 0\n'
                                    '    except Exception as exc:\n'
                                    '        print("Gateway test failed:", str(exc) if isinstance(exc, '
                                    'm.AttemptFailed) else m.safe_error(exc))\n'
                                    '        return 1\n'
                                    '    finally:\n'
                                    '        store.set_run(run, "failed" if failed else "completed")\n'
                                    '        print("Local run ID:", run)\n'
                                    '\n'
                                    'if __name__ == "__main__":\n'
                                    '    raise SystemExit(main())\n',
 'app/operations/claude_gateway.py': '"""Claude through the organization-provided OpenAI-compatible chat '
                                     'endpoint."""\n'
                                     'import os\n'
                                     'import re\n'
                                     '\n'
                                     'from dotenv import dotenv_values\n'
                                     '\n'
                                     'BASE_URL = "https://aicp.us.deloitte.com/v1"\n'
                                     'DEFAULT_MODEL = "@anthropic/claude-fable-5"\n'
                                     'KEY_NAME = "CLAUDE_GATEWAY_API_KEY"\n'
                                     '\n'
                                     '\n'
                                     'def validate_model(model: str) -> str:\n'
                                     '    # Accept gateway Claude IDs, not arbitrary URLs or direct provider '
                                     'IDs.\n'
                                     '    if not '
                                     're.fullmatch(r"@anthropic/claude-[a-zA-Z0-9][a-zA-Z0-9._-]*", model):\n'
                                     '        raise ValueError("Use a gateway Claude ID, for example " + '
                                     'DEFAULT_MODEL)\n'
                                     '    return model\n'
                                     '\n'
                                     '\n'
                                     'def credential() -> str:\n'
                                     '    # The organization gateway key must never be used for direct '
                                     'Anthropic.\n'
                                     '    # Do not fall back to ANTHROPIC_API_KEY or OPENAI_API_KEY.\n'
                                     '    value = os.environ.get(KEY_NAME) or dotenv_values(".env", '
                                     'interpolate=False).get(KEY_NAME)\n'
                                     '    return str(value or "").strip()\n'
                                     '\n'
                                     '\n'
                                     'def build(model: str = DEFAULT_MODEL, timeout: int = 30):\n'
                                     '    model = validate_model(model)\n'
                                     '    key = credential()\n'
                                     '    if not key:\n'
                                     '        raise ValueError("Missing CLAUDE_GATEWAY_API_KEY")\n'
                                     '    from langchain_openai import ChatOpenAI\n'
                                     '\n'
                                     '    return ChatOpenAI(\n'
                                     '        model=model,\n'
                                     '        api_key=key,\n'
                                     '        base_url=BASE_URL,\n'
                                     '        timeout=timeout,\n'
                                     '        max_retries=0,\n'
                                     '        use_responses_api=False,\n'
                                     '        streaming=False,\n'
                                     '        disable_streaming=True,  # The supplied sample verifies '
                                     'non-streaming Chat Completions only.\n'
                                     '    )\n'}

PATCHES = {'app/operations/model_runtime.py': [('from app.operations import store, policy, chat_control, ui_safety',
                                      'from app.operations import store, policy, chat_control, ui_safety, '
                                      'claude_gateway'),
                                     ('SDK = '
                                      '{"gemini":"langchain_google_genai","anthropic":"langchain_anthropic"}',
                                      'SDK = '
                                      '{"gemini":"langchain_google_genai","anthropic":"langchain_anthropic","claude_gateway":"langchain_openai"}'),
                                     ('provider:Literal["gemini","anthropic"]',
                                      'provider:Literal["gemini","anthropic","claude_gateway"]'),
                                     ('    def model_id(cls,v):\n        if not re.fullmatch',
                                      '    def model_id(cls,v,info):\n'
                                      '        if info.data.get("provider")=="claude_gateway":\n'
                                      '            return claude_gateway.validate_model(v)\n'
                                      '        if not re.fullmatch'),
                                     ('    # Never expose or persist key values in the catalog.',
                                      '    # Never expose or persist key values in the catalog.\n'
                                      '    if provider=="claude_gateway":return claude_gateway.credential()'),
                                     ('    key=credential(spec["provider"])\n'
                                      '    timeout=getattr(config.settings,"request_timeout",30)',
                                      '    timeout=getattr(config.settings,"request_timeout",30)\n'
                                      '    if spec["provider"]=="claude_gateway":\n'
                                      '        return claude_gateway.build(spec["model"],timeout)\n'
                                      '    key=credential(spec["provider"])')],
 'app/agents/graph.py': [('    model = get_model()\n'
                          '    if tools:\n'
                          '        model = model.bind_tools(tools)\n'
                          '    messages = [',
                          '    # Model selection and tool binding are owned by model_runtime.\n'
                          '    messages = [')],
 'frontend/src/features/models/modelsApi.ts': [("provider:'gemini'|'anthropic';",
                                                "provider:'gemini'|'anthropic'|'claude_gateway';")],
 'frontend/src/features/models/ModelPages.tsx': [('onChange={e=>setForm({...form,provider:e.target.value as '
                                                  "ModelSpec['provider']})}",
                                                  'onChange={e=>setForm({...form,provider:e.target.value as '
                                                  "ModelSpec['provider'],model:e.target.value==='claude_gateway'?'@anthropic/claude-fable-5':''})}"),
                                                 ('<option value="anthropic">Claude / Anthropic</option>',
                                                  '<option value="anthropic">Claude / Anthropic '
                                                  '(direct)</option><option value="claude_gateway">Claude / '
                                                  'Deloitte gateway</option>'),
                                                 ('Use provider-published model IDs and prices. Leave '
                                                  'unknown rates blank. API keys are read only on the '
                                                  'backend.',
                                                  'Use provider-authorized model IDs and prices. Leave '
                                                  'unknown rates blank. Gateway credentials use '
                                                  'CLAUDE_GATEWAY_API_KEY on the backend; they are never '
                                                  'entered here.')],
 'app/api/ui_settings.py': [('    claude = bool(lookup("anthropic_api_key"))',
                             '    claude = bool(lookup("anthropic_api_key"))\n'
                             '    gateway = bool(lookup("claude_gateway_api_key"))'),
                            ('"gemini_key_present": gemini, "claude_key_present": claude}',
                             '"gemini_key_present": gemini, "claude_key_present": claude, '
                             '"gateway_key_present": gateway}')],
 'frontend/src/api/types.ts': [('claude_key_present:boolean};',
                                'claude_key_present:boolean; gateway_key_present?:boolean};')],
 'frontend/src/components/Shell.tsx': [("data?.llm.key_status==='missing'?",
                                        "data?.llm.key_status==='missing'&&!data.llm.gateway_key_present?")],
 'frontend/src/pages/Settings.tsx': [('Presence is not a live API test.</p>}',
                                      'Presence is not a live API test. Gateway key: '
                                      "{data.llm.gateway_key_present?'Present':'Not configured'}. Select the "
                                      'active provider in Models.</p>}')],
 'app/operations/workflows.py': [('        reply = policy.model_call(run_id, "workflow_draft", get_model(), '
                                  'messages)',
                                  '        from app.operations import model_runtime\n'
                                  '        reply = model_runtime.chat_call(run_id, "workflow_draft", '
                                  'messages, [], get_model)')],
 'scripts/compare_lumi_prompts.py': [('from app.operations import store,policy,ui_monitoring',
                                      'from app.operations import store,model_runtime,ui_monitoring'),
                                     ('    model=get_model()\n',
                                      '    # Use the selected catalog model for each evaluation run.\n'),
                                     ('reply=policy.model_call(run,"evaluation",model,[SystemMessage(content=prompt),HumanMessage(content=question)])',
                                      'reply=model_runtime.chat_call(run,"evaluation",[SystemMessage(content=prompt),HumanMessage(content=question)],[],get_model)')],
 'scripts/evaluate_assistant.py': [('from app.operations import store, supervisor, policy',
                                    'from app.operations import store, supervisor, model_runtime'),
                                   ('reply = policy.model_call(run, "judge", get_model(), [',
                                    'reply = model_runtime.chat_call(run, "judge", ['),
                                   ('                            ])\n                            judge_ok',
                                    '                            ], [], get_model)\n'
                                    '                            judge_ok')]}
def safe(root, rel):
    p=root/rel
    if p.is_symlink() or any(x.is_symlink() for x in p.parents if x!=root):
        raise ValueError("Symbolic links not supported: "+rel)
    return p

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",default=".")
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    root=Path(args.root).resolve()
    required=['app/main.py', 'app/api/ui_workflows.py', 'app/operations/ui_workflows.py', 'frontend/src/App.tsx', 'frontend/src/features/workflows/WorkflowPages.tsx']
    if not all((root/n).is_file() for n in required):
        parser.error("Install Lumi through milestone 10 first.")
    planned={}
    try:
        for name,content in FILES.items():
            p=safe(root,name)
            if p.exists():
                if not p.is_file() or p.read_text(encoding="utf-8")!=content:
                    raise ValueError("Conflicting file: "+name+"; no files written.")
                print("UNCHANGED",name)
            else:
                planned[p]=content
                print("NEW",name)
        for name,hunks in PATCHES.items():
            p=safe(root,name)
            current=p.read_text(encoding="utf-8")
            updated=current
            for before,after in hunks:
                if after in updated:continue
                if updated.count(before)!=1:
                    raise ValueError("Could not uniquely patch "+name+"; no files written. Share the file.")
                updated=updated.replace(before,after,1)
            if updated!=current:
                planned[p]=updated
                print("PATCH",name)
            else: print("UNCHANGED",name)
        backup_root=safe(root,".lumi_claude_gateway_backup")
        if backup_root.exists() and not backup_root.is_dir():
            raise ValueError("Invalid backup directory")
    except (ValueError,OSError) as e:
        parser.error(str(e))
    if not args.apply:
        print("Preview only. Use --apply to install.")
        return
    backup=backup_root/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    for p in planned:
        if p.exists():
            destination=backup/p.relative_to(root)
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p,destination)
    for p,content in planned.items():
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content,encoding="utf-8")
    print("Installed",len(planned),"files.")
    if backup.exists():print("Original sources backed up to",backup)
    print("Read docs/CLAUDE-GATEWAY.md. Install langchain-openai in your backend venv.")
if __name__=="__main__":main()
