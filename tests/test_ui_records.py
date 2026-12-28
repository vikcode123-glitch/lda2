"""Exercises the actual SQL transaction and API against temporary SQLite data."""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from fastapi import HTTPException, FastAPI
from fastapi.testclient import TestClient
from app.api import ui_records as ui
from app.operations import access

SCHEMA = """
CREATE TABLE tasks(id TEXT PRIMARY KEY, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, version INTEGER NOT NULL, deleted_at TEXT,
title TEXT NOT NULL, description TEXT NOT NULL, status TEXT NOT NULL, priority TEXT NOT NULL, due_date TEXT);
CREATE TABLE notes(id TEXT PRIMARY KEY, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, version INTEGER NOT NULL, deleted_at TEXT,
title TEXT NOT NULL, content TEXT NOT NULL);
CREATE TABLE change_history(id TEXT PRIMARY KEY,entity_type TEXT NOT NULL,entity_id TEXT NOT NULL,version INTEGER NOT NULL,action TEXT NOT NULL,snapshot TEXT NOT NULL,source TEXT NOT NULL,created_at TEXT NOT NULL);
"""

def cmd(action, item=None, **kw):
    return ui.Command(request_id=uuid4(),action=action,record_id=item["id"] if item else None,expected_version=item["version"] if item else None,**kw)

class Tests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=Path(folder.name)))
        for module in (ui,access):
            p=patch.object(module,"config",cfg);p.start();self.addCleanup(p.stop)
        with sqlite3.connect(Path(folder.name)/"assistant.db") as db:db.executescript(SCHEMA)

    def create(self,kind="notes",**data):
        return ui.change(kind,cmd("create",data={"title":"Demo",**data}))[0]

    def test_retry_and_history_only_once(self):
        c=cmd("create",data={"title":"Same","content":"Text"})
        first,fresh=ui.change("notes",c)
        second,replayed=ui.change("notes",c)
        self.assertTrue(fresh);self.assertFalse(replayed);self.assertEqual(first,second)
        self.assertEqual(len(ui.history("notes",first["id"])),1)
        c.data["content"]="Different"
        with self.assertRaises(HTTPException) as e:ui.change("notes",c)
        self.assertEqual(e.exception.status_code,409)

    def test_concurrent_retry(self):
        c=cmd("create",data={"title":"Same","content":"Text"})
        with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(lambda _:ui.change("notes",c),range(4)))
        self.assertEqual(len({x[0]["id"] for x in out}),1)
        self.assertEqual(sum(x[1] for x in out),1)

    def test_conflict_and_restore_version(self):
        first=self.create(content="Original",pinned=True)
        second=ui.change("notes",cmd("update",first,data={"title":"Demo","content":"Server edit","pinned":False}))[0]
        with self.assertRaises(HTTPException) as e:ui.change("notes",cmd("update",first,data={"title":"Mine","content":"Unsaved"}))
        self.assertEqual(e.exception.status_code,409)
        self.assertEqual(e.exception.detail["current"]["content"],"Server edit")
        third=ui.change("notes",cmd("restore_version",second,restore_version=1))[0]
        self.assertEqual((third["version"],third["content"],third["pinned"]),(3,"Original",True))
        self.assertEqual(len(ui.history("notes",first["id"])),3)

    def test_archive_trash_restore(self):
        a=self.create()
        b=ui.change("notes",cmd("archive",a))[0]
        self.assertTrue(b["archived"])
        with ui.database() as db:self.assertEqual(ui.get_record(db,"notes",a["id"])["archived"],True)
        c=ui.change("notes",cmd("delete",b))[0]
        self.assertIsNotNone(c["deleted_at"])
        d=ui.change("notes",cmd("restore_deleted",c))[0]
        self.assertIsNone(d["deleted_at"]);self.assertFalse(d["archived"]);self.assertEqual(d["version"],4)

    def test_filter_sort_pagination_and_auth(self):
        self.create("tasks",title="A",priority="high",project="Alpha")
        self.create("tasks",title="B",priority="low",project="Beta")
        self.create("tasks",title="A2",priority="high",project="Alpha")
        app=FastAPI();app.include_router(ui.router);app.add_middleware(access.LocalAccessMiddleware)
        with patch.dict("os.environ",{"ASSISTANT_API_TOKEN":"X"*32}):
            client=TestClient(app)
            self.assertEqual(client.get("/api/ui/records/tasks").status_code,401)
            p=client.get("/api/ui/records/tasks",params={"q":"A","project":"Alpha","priority":"high","sort":"title","direction":"asc","limit":1,"offset":1},headers={"X-Assistant-Token":"X"*32})
            self.assertEqual(p.status_code,200,p.text)
            self.assertEqual(p.json()["total"],2);self.assertEqual(p.json()["items"][0]["title"],"A2")
            p=client.get("/api/ui/records/tasks",params={"q":"%"},headers={"X-Assistant-Token":"X"*32})
            self.assertEqual(p.json()["total"],0)

    def test_bad_dates_and_rollback(self):
        with self.assertRaises(HTTPException):ui.change("tasks",cmd("create",data={"title":"Bad","due_date":"2026-12-28T10:00:00"}))
        with ui.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],0)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM ui_record_requests").fetchone()[0],0)
        c=cmd("create",data={"title":"Rollback"})
        with patch.object(ui,"add_history",side_effect=RuntimeError("fault")):
            with self.assertRaises(RuntimeError):ui.change("notes",c)
        with ui.database() as db:self.assertEqual(db.execute("SELECT COUNT(*) FROM notes").fetchone()[0],0)
        self.assertTrue(ui.change("notes",c)[1])

    def test_legacy_snapshot_restore(self):
        item=self.create(content="New")
        import json
        with ui.database(write=True) as db:
            old={"id":item["id"],"title":"Legacy","content":"Old","version":0}
            db.execute("INSERT INTO change_history VALUES(?,?,?,?,?,?,?,?)",(str(uuid4()),"notes",item["id"],0,"create",json.dumps(old),"user",ui.now()))
        # Original backend history records use JSON string snapshots. Restore normal version 1.
        self.assertEqual(ui.history("notes",item["id"])[-1]["snapshot"]["title"],"Legacy")
        self.assertTrue(ui.change("notes",cmd("restore_version",item,restore_version=1))[1])

if __name__=="__main__":unittest.main()
