"""No network, no LLM key; uses an isolated temporary operations database."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import BaseModel

from app.operations import policy, privacy, store, supervisor, workflows


class Args(BaseModel):
    title: str


class FakeTool:
    name = "create_task"
    count = 0

    def get_input_schema(self):
        return Args

    def invoke(self, args):
        self.count += 1
        return {"title": args["title"], "id": str(self.count)}


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        fake = SimpleNamespace(settings=SimpleNamespace(data_dir=Path(self.temp.name)))
        p = patch.object(store, "config", fake)
        p.start()
        self.addCleanup(p.stop)
        self.tool = FakeTool()
        p = patch.object(policy, "get_tools", return_value={"create_task": self.tool})
        p.start()
        self.addCleanup(p.stop)
        self.run_id = store.new_run("test", "thread")

    def action(self, key="one", dry_run=False):
        return policy.plan_action(
            self.run_id, key, "tasks", "create_task", {"title": "Test"},
            {"create_task"}, dry_run,
        )

    def test_approval_is_exactly_once_for_completed_action(self):
        action = self.action()
        self.assertEqual(action["status"], "awaiting_approval")
        self.assertEqual(self.tool.count, 0)
        policy.decide(action["approval_id"], True)
        for _ in range(2):
            result = policy.execute_action(self.run_id, "tasks", action, {"create_task"})
            self.assertEqual(result["status"], "completed")
        self.assertEqual(self.tool.count, 1)

    def test_rejection(self):
        action = self.action()
        policy.decide(action["approval_id"], False)
        result = policy.execute_action(self.run_id, "tasks", action, {"create_task"})
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(self.tool.count, 0)

    def test_mutation_of_approved_arguments_is_blocked(self):
        action = self.action()
        policy.decide(action["approval_id"], True)
        action["args"]["title"] = "Different"
        self.assertEqual(policy.execute_action(
            self.run_id, "tasks", action, {"create_task"})["status"], "blocked")
        self.assertEqual(self.tool.count, 0)

    def test_uncertain_write_not_retried(self):
        action = self.action()
        policy.decide(action["approval_id"], True)
        with store.db() as conn:
            conn.execute("UPDATE approvals SET status='executing' WHERE id=?",
                         (action["approval_id"],))
        result = policy.execute_action(self.run_id, "tasks", action, {"create_task"})
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(self.tool.count, 0)

    def test_dry_run(self):
        action = self.action(dry_run=True)
        self.assertEqual(action["status"], "would_require_approval")
        policy.execute_action(self.run_id, "tasks", action, {"create_task"})
        self.assertEqual(self.tool.count, 0)
        self.assertEqual(policy.approvals(self.run_id), [])

    def test_unknown_tool_and_scope(self):
        action = policy.plan_action(self.run_id, "key", "tasks", "shell", {}, {"shell"})
        self.assertEqual(action["status"], "blocked")
        action = policy.plan_action(self.run_id, "key", "knowledge", "create_task",
                                    {"title": "x"}, set())
        self.assertEqual(action["status"], "blocked")

    def test_expiry(self):
        action = self.action()
        with store.db() as conn:
            conn.execute("UPDATE approvals SET deadline=0 WHERE id=?", (action["approval_id"],))
        with self.assertRaises(ValueError):
            policy.decide(action["approval_id"], True)

    def test_audit_tampering(self):
        self.assertTrue(store.verify_audit()["valid"])
        with store.db() as conn:
            conn.execute("UPDATE audit SET detail='changed' WHERE seq=1")
        self.assertFalse(store.verify_audit()["valid"])

    def test_privacy(self):
        text = "Contact me: alice@example.test"
        hidden = privacy.mask("one", text)
        self.assertNotIn("alice@example.test", hidden)
        self.assertEqual(privacy.mask("one", text), hidden)
        self.assertEqual(privacy.unmask("one", hidden), text)
        self.assertEqual(privacy.unmask("two", hidden), hidden)

    def test_routing_and_feedback(self):
        self.assertEqual(supervisor.route("create a task"), "tasks")
        self.assertEqual(supervisor.route("calendar and tasks"), "tasks+calendar")
        supervisor.correct("hello", "knowledge")
        self.assertEqual(supervisor.route("Hello"), "knowledge")
        with self.assertRaises(ValueError):
            supervisor.register_agent("reader", "Read", ["create_task"])

    def test_workflow_preview_and_variables(self):
        spec = {"name": "Example", "steps": [
            {"name": "task", "tool": "create_task",
             "args": {"title": "$input.title"}, "repeat": 2}
        ]}
        preview = workflows.preview(spec)
        self.assertEqual(len(preview["steps"]), 2)
        self.assertEqual(self.tool.count, 0)
        self.assertEqual(workflows.resolve("$input.title", {"input": {"title": "X"}}), "X")
        with self.assertRaises(ValueError):
            workflows.resolve("$input.missing", {"input": {}})

    def test_workflow_pause_and_resume(self):
        spec = workflows.validate_spec({"name": "test", "steps": [
            {"name": "task", "tool": "create_task", "args": {"title": "$input.title"}}
        ]})
        run_id = store.new_run("workflow", "test", {
            "steps": workflows.expand(spec), "input": {"title": "Test"},
            "cursor": 0, "results": {}, "planned": None,
        })
        run = workflows.advance_workflow(run_id)
        self.assertEqual(run["status"], "waiting_approval")
        approval_id = policy.approvals(run_id)[0]["id"]
        policy.decide(approval_id, True)
        self.assertEqual(workflows.advance_workflow(run_id)["status"], "completed")
        self.assertEqual(workflows.advance_workflow(run_id)["status"], "completed")
        self.assertEqual(self.tool.count, 1)

    def test_model_fault_and_usage(self):
        class SlowFailure:
            def invoke(self, messages):
                raise TimeoutError("simulated")
        with self.assertRaises(TimeoutError):
            policy.model_call(self.run_id, "test", SlowFailure(), [])
        report = store.report_usage()
        self.assertEqual(report["calls"], 1)
        self.assertEqual(report["failures"], 1)


if __name__ == "__main__":
    unittest.main()
