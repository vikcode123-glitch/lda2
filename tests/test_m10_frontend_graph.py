"""Graph and UI API integration tests. Run in the real project virtualenv."""
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from app.agents import graph
from app.api import threads as api
from app.operations import access, policy, store, threads


class FrontendGraphTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        cfg = SimpleNamespace(settings=SimpleNamespace(data_dir=Path(self.tmp.name)))
        graph.get_graph.cache_clear()
        for module in (store, graph, access):
            p = patch.object(module, "config", cfg)
            p.start()
            self.addCleanup(p.stop)
        def close():
            graph.get_graph().checkpointer.conn.close()
            graph.get_graph.cache_clear()
        self.addCleanup(close)
        self.writes = []
        writes = self.writes

        @tool
        def create_task(title: str) -> dict:
            """Create a local task."""
            writes.append(title)
            return {"title": title}

        self.p = patch.object(policy, "get_tools", return_value={"create_task": create_task})
        self.p.start()
        self.addCleanup(self.p.stop)

    def test_pause_cancel_then_new_message(self):
        class Model:
            def bind_tools(self, tools):
                return self
            def invoke(self, messages):
                if isinstance(messages[-1], ToolMessage):
                    return AIMessage(content="Task finished.")
                if messages[-1].content == "create a task":
                    return AIMessage(content="", tool_calls=[
                        {"name": "create_task", "args": {"title": "Demo"}, "id": "test-call"}
                    ])
                return AIMessage(content="Hello again.")
        with patch.object(graph, "get_model", return_value=Model()):
            output = list(graph.stream_graph("create a task", "sample"))
            paused = next(e for e in output if e["type"] == "approval_required")
            self.assertEqual(api.status("sample")["status"], "waiting_approval")
            # Even a previously approved action must not start after cancellation.
            policy.decide(paused["approvals"][0]["id"], True)
            result = graph.cancel_graph("sample", paused["run_id"])
            self.assertEqual(result["status"], "cancelled")
            self.assertEqual(self.writes, [])
            self.assertEqual(policy.approvals(paused["run_id"])[0]["status"], "cancelled")
            self.assertTrue(api.status("sample")["can_send"])
            list(graph.stream_graph("hello", "sample"))
            history = api.transcript("sample", 100, 0)["messages"]
            self.assertEqual(history[0]["content"], "create a task")
            self.assertEqual(history[-1]["content"], "Hello again.")
            graph.get_graph().checkpointer.conn.close()
            graph.get_graph.cache_clear()
            self.assertEqual(api.transcript("sample", 100, 0)["messages"], history)

    def test_stop_while_model_is_running(self):
        started = threading.Event()
        release = threading.Event()
        class Model:
            def bind_tools(self, tools):
                return self
            def invoke(self, messages):
                started.set()
                if not release.wait(10):
                    raise RuntimeError("Test timeout")
                return AIMessage(content="Should not appear.")
        with patch.object(graph, "get_model", return_value=Model()):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(lambda: list(graph.stream_graph("hello", "active")))
                try:
                    self.assertTrue(started.wait(10))
                    run_id = api.status("active")["run_id"]
                    self.assertEqual(graph.cancel_graph("active", run_id)["status"], "cancel_requested")
                finally:
                    release.set()
                events = future.result(timeout=10)
            self.assertEqual(events[-1]["status"], "cancelled")
            self.assertFalse(any(e.get("content") == "Should not appear." for e in events))
            self.assertTrue(api.status("active")["can_send"])

    def test_threads_http_and_auth(self):
        app = FastAPI()
        app.add_middleware(access.LocalAccessMiddleware)
        app.include_router(api.router)
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/threads").status_code, 401)
            headers = {"X-Assistant-Token": access.local_token()}
            response = client.post("/api/threads", json={"title":"Demo"}, headers=headers)
            self.assertEqual(response.status_code, 201)
            tid = response.json()["id"]
            self.assertTrue(client.get(f"/api/threads/{tid}", headers=headers).json()["can_send"])
            self.assertEqual(client.get(f"/api/threads/{tid}/messages", headers=headers).json()["total"], 0)
            self.assertEqual(client.patch(f"/api/threads/{tid}", json={"title":"Changed"}, headers=headers).json()["title"], "Changed")
            self.assertEqual(client.post(f"/api/threads/{tid}/archive", headers=headers).status_code, 200)
            self.assertEqual(client.get("/api/threads", headers=headers).json()["threads"], [])
            self.assertEqual(client.post(f"/api/threads/{tid}/restore", headers=headers).status_code, 200)
            self.assertEqual(client.get("/api/threads/no-such-id", headers=headers).status_code, 404)


if __name__ == "__main__":
    unittest.main()
