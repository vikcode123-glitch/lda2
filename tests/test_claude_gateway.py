"""Offline integration checks: no network requests or real credentials."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app.operations import claude_gateway as g, model_runtime as m, store


class GatewayTests(unittest.TestCase):
    def test_exact_model_and_endpoint(self):
        factory = Mock()
        module = SimpleNamespace(ChatOpenAI=factory)
        with patch.dict(os.environ, {g.KEY_NAME: "synthetic-key"}, clear=True), patch.dict("sys.modules", {"langchain_openai": module}):
            g.build(g.DEFAULT_MODEL, 45)
        factory.assert_called_once_with(model="@anthropic/claude-fable-5",
            api_key="synthetic-key", base_url="https://aicp.us.deloitte.com/v1",
            timeout=45, max_retries=0, use_responses_api=False, streaming=False, disable_streaming=True)

    def test_key_isolation(self):
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "direct", "OPENAI_API_KEY": "other"}, clear=True), patch.object(g, "dotenv_values", return_value={}):
            self.assertEqual(g.credential(), "")
            with self.assertRaisesRegex(ValueError, "CLAUDE_GATEWAY_API_KEY"):
                g.build()
        with patch.dict(os.environ, {g.KEY_NAME:"gateway-only"}, clear=True), patch.object(m,"dotenv_values",return_value={}):
            self.assertEqual(m.credential("claude_gateway"), "gateway-only")
            self.assertNotEqual(m.credential("anthropic"), "gateway-only")

    def test_catalog_validation(self):
        spec = m.ModelSpec(provider="claude_gateway", model=g.DEFAULT_MODEL)
        self.assertEqual(spec.model, g.DEFAULT_MODEL)
        for provider, model in [("claude_gateway","claude-direct"), ("claude_gateway","https://example.org"),
                                ("anthropic",g.DEFAULT_MODEL)]:
            with self.assertRaises(ValueError):
                m.ModelSpec(provider=provider, model=model)

    def test_catalog_builder_does_not_invoke_legacy(self):
        factory = Mock(side_effect=AssertionError("Legacy not needed"))
        spec = {"id":"gateway", "provider":"claude_gateway", "model":g.DEFAULT_MODEL}
        with patch.object(m,"availability",return_value=None), patch.object(g,"build",return_value="gateway-model") as build:
            self.assertEqual(m.build(spec,factory), "gateway-model")
            build.assert_called_once()
        factory.assert_not_called()

    def test_gateway_run_uses_catalog_policy_and_binding(self):
        with tempfile.TemporaryDirectory() as temp:
            cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=Path(temp), request_timeout=30))
            with patch.object(store,"config",cfg),patch.object(m,"config",cfg),patch.object(m,"availability",return_value=None),patch.object(m.chat_control,"cancelled",return_value=False),patch.object(m.policy,"rules",return_value={"max_daily_model_calls":10,"max_run_model_calls":5,"daily_cost_alert_usd":100}),patch.object(m.ui_safety,"budget"):
                mid=m.add(m.ModelSpec(provider="claude_gateway",model=g.DEFAULT_MODEL))
                with store.db() as c:
                    c.execute("UPDATE ui_models SET test_status='completed' WHERE id=?", (mid,))
                m.select(mid, [])
                rid=store.new_run("chat","gateway-test")
                fake=Mock()
                reply=SimpleNamespace(usage_metadata={"input_tokens":8,"output_tokens":3},tool_calls=[])
                fake.bind_tools.return_value.invoke.return_value=reply
                legacy=Mock(side_effect=AssertionError("Legacy must not be called"))
                with patch.object(g,"build",return_value=fake):
                    self.assertIs(m.chat_call(rid,"tasks",[],["test-tool"],legacy),reply)
                fake.bind_tools.assert_called_once_with(["test-tool"])
                legacy.assert_not_called()
                rows=m.report(rid)["attempts"]
                self.assertEqual(rows[0]["provider"],"claude_gateway")
                self.assertEqual(rows[0]["model"],g.DEFAULT_MODEL)
                self.assertEqual(rows[0]["input_tokens"],8)
                self.assertIsNone(rows[0]["cost"])

if __name__=="__main__": unittest.main()
