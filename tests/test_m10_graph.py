"""Run this in your existing M7 virtual environment; no API key needed."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool

from app.agents import graph
from app.operations import policy, store


class GraphTests(unittest.TestCase):
    def test_approval_interrupt_resumes_same_thread_once(self):
        writes = []

        @tool
        def create_task(title: str) -> dict:
            """Create a local task."""
            writes.append(title)
            return {"title": title}

        class Model:
            def bind_tools(self, tools):
                return self

            def invoke(self, messages):
                if isinstance(messages[-1], ToolMessage):
                    return AIMessage(content="Task finished.")
                return AIMessage(content="", tool_calls=[
                    {"name": "create_task", "args": {"title": "Demo"}, "id": "test-call"}
                ])

        with tempfile.TemporaryDirectory() as folder:
            cfg = SimpleNamespace(settings=SimpleNamespace(data_dir=Path(folder)))
            graph.get_graph.cache_clear()
            with patch.object(graph, "config", cfg), patch.object(store, "config", cfg), \
                 patch.object(graph, "get_model", return_value=Model()), \
                 patch.object(policy, "get_tools", return_value={"create_task": create_task}):
                try:
                    events = list(graph.stream_graph("create a task", "test"))
                    paused = next(event for event in events if event["type"] == "approval_required")
                    self.assertEqual(writes, [])
                    policy.decide(paused["approvals"][0]["id"], True)
                    output = list(graph.resume_graph("test"))
                    self.assertEqual(writes, ["Demo"])
                    self.assertTrue(any(event["type"] == "run_status" for event in output))
                    with self.assertRaises(ValueError):
                        list(graph.resume_graph("test"))
                    self.assertEqual(writes, ["Demo"])
                finally:
                    compiled = graph.get_graph()
                    compiled.checkpointer.conn.close()
                    graph.get_graph.cache_clear()


if __name__ == "__main__":
    unittest.main()
