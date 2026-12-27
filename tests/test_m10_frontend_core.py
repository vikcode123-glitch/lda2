"""Offline UI-readiness tests: no live model/API key or production DB."""
import sqlite3
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.operations import chat_control, dashboard, policy, store, threads
from app.reminders import service, storage


class FrontendCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        cfg = SimpleNamespace(settings=SimpleNamespace(data_dir=self.path))
        for module in (store, storage, dashboard):
            p = patch.object(module, "config", cfg)
            p.start()
            self.addCleanup(p.stop)

    def test_metadata_lifecycle(self):
        item = threads.create()
        tid = item["id"]
        threads.begin(tid, "  First   question ")
        self.assertEqual(threads.get(tid)["title"], "First question")
        threads.rename(tid, "Renamed")
        threads.begin(tid, "Another question")
        self.assertEqual(threads.get(tid)["title"], "Renamed")
        threads.archive(tid, True)
        self.assertEqual(threads.list_threads(), [])
        self.assertTrue(threads.list_threads(True)[0]["archived"])
        with self.assertRaises(ValueError):
            threads.begin(tid, "Blocked")
        threads.archive(tid, False)
        self.assertEqual(len(threads.list_threads()), 1)

    def test_import_old_and_exclude_previews(self):
        run = store.new_run("chat", "old-thread")
        store.set_run(run, "completed")
        store.new_run("chat", "preview-private")
        store.new_run("workflow", "other")
        items = threads.list_threads()
        self.assertEqual([item["id"] for item in items], ["old-thread"])
        self.assertEqual(items[0]["last_run_status"], "completed")

    def test_cancel_revoke_once_and_keep_committed_actions(self):
        run = store.new_run("chat", "test")
        with store.db() as conn:
            for i, status in enumerate(("pending", "approved", "executing", "completed", "rejected")):
                conn.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,?,?)",
                             (str(i), run, "tasks", "create_task", "{}", status,
                              store.now()+300, '{"status":"completed","result":{"id":"kept"}}' if i==3 else None))
        with chat_control.reserve("test") as control:
            chat_control.bind(control, run)
            self.assertEqual(chat_control.request("test", run)["status"], "cancel_requested")
            self.assertTrue(chat_control.cancelled(run))
        self.assertTrue(threads.stop_requested(run))
        with store.db() as conn:
            states = [r["status"] for r in conn.execute("SELECT status FROM approvals ORDER BY id")]
        self.assertEqual(states, ["cancelled", "cancelled", "executing", "completed", "rejected"])
        self.assertEqual(threads.stopped_tool_result(run, "3")["result"]["id"], "kept")
        self.assertEqual(threads.stopped_tool_result(run, "2")["status"], "uncertain")
        self.assertEqual(threads.stopped_tool_result(run, "0")["status"], "cancelled")
        self.assertTrue(store.verify_audit()["valid"])

    def test_duplicate_request_and_stale_run_id(self):
        run = store.new_run("chat", "test")
        with chat_control.reserve("test") as control:
            chat_control.bind(control, run)
            with self.assertRaises(ValueError):
                with chat_control.reserve("test"):
                    pass
            with self.assertRaises(ValueError):
                chat_control.request("test", "wrong")
            self.assertFalse(control.event.is_set())
        self.assertIsNone(chat_control.active_info("test"))

    def test_queued_cancel_does_not_acquire_busy_graph(self):
        lock = threading.Lock()
        lock.acquire()
        try:
            with chat_control.reserve("queued") as control:
                chat_control.request("queued")
                with chat_control.graph_lock(lock, control) as acquired:
                    self.assertFalse(acquired)
        finally:
            lock.release()

    def test_cancel_flag_survives_rebind(self):
        run = store.new_run("chat", "old")
        threads.request_stop(run)
        with chat_control.reserve("old") as control:
            chat_control.bind(control, run)
            self.assertTrue(control.event.is_set())

    def test_dashboard_counts_real_local_records(self):
        now = datetime.now(timezone.utc)
        with sqlite3.connect(self.path / "assistant.db") as conn:
            conn.executescript("""
            CREATE TABLE tasks(status TEXT,deleted_at TEXT);
            INSERT INTO tasks VALUES('todo',NULL),('in_progress',NULL),('completed',NULL),('todo','deleted');
            CREATE TABLE events(start_time TEXT,end_time TEXT,deleted_at TEXT);
            CREATE TABLE notes(deleted_at TEXT);
            INSERT INTO notes VALUES(NULL),('deleted');
            CREATE TABLE jobs(status TEXT);
            INSERT INTO jobs VALUES('running'),('queued');
            """)
            conn.execute("INSERT INTO events VALUES(?,?,NULL)",
                         ((now-timedelta(minutes=1)).isoformat(), (now+timedelta(minutes=1)).isoformat()))
        threads.create("Dashboard")
        policy.make_approval(store.new_run("chat", "test"), "call", "tasks", "create_task", {})
        service.create_reminder({"title":"Future", "due_at":(now+timedelta(hours=1)).isoformat()})
        service.create_reminder({"title":"Past", "due_at":(now-timedelta(minutes=1)).isoformat()})
        service.tick(int(now.timestamp()))
        d = dashboard.overview()
        self.assertEqual(d["pending_tasks"], 2)
        self.assertEqual(d["completed_tasks"], 1)
        self.assertEqual(d["today_events"], 1)
        self.assertEqual(d["total_notes"], 1)
        self.assertEqual(d["running_jobs"], 1)
        self.assertEqual(d["active_reminders"], 1)
        self.assertEqual(d["unread_notifications"], 1)
        self.assertEqual(d["pending_approvals"], 1)
        self.assertEqual(d["total_conversations"], 2)
        self.assertEqual(d["warnings"], [])

    def test_dashboard_missing_db_not_created(self):
        d = dashboard.overview()
        self.assertIsNone(d["pending_tasks"])
        self.assertFalse((self.path / "assistant.db").exists())
        self.assertTrue(d["warnings"])


if __name__ == "__main__":
    unittest.main()
