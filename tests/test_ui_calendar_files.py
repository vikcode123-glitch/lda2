import os
import sqlite3
import tempfile
import unittest
import json
from pathlib import Path
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
from fastapi import HTTPException
from app.api import ui_calendar as c, ui_files as f, ui_records

UTC=timezone.utc
def dt(s): return datetime.fromisoformat(s).replace(tzinfo=UTC)
def cmd(action, **kw):return c.CalendarCommand(request_id=uuid4(),action=action,**kw)
def spec(a="2026-03-02T09:00",b="2026-03-02T10:00",**kw):
    return c.EventData(title="Study",start_local=a,end_local=b,**kw)

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        old=Path.cwd();os.chdir(self.root);self.addCleanup(os.chdir,old)
        for module,attr,value in [(ui_records,"config",SimpleNamespace(settings=SimpleNamespace(data_dir=self.root))),(f,"PERMISSIONS_FILE",self.root/"workspace_permissions.json")]:
            p=patch.object(module,attr,value);p.start();self.addCleanup(p.stop)
        with sqlite3.connect(self.root/"assistant.db") as db:
            db.executescript("""CREATE TABLE events(id TEXT PRIMARY KEY,title TEXT,start_time TEXT,end_time TEXT,description TEXT,created_at TEXT,updated_at TEXT,version INTEGER,deleted_at TEXT);
            CREATE TABLE change_history(id TEXT PRIMARY KEY,entity_type TEXT,entity_id TEXT,version INTEGER,action TEXT,snapshot TEXT,source TEXT,created_at TEXT);""")
        self.workspace=self.root/"workspace";self.workspace.mkdir()
        self.reference=self.workspace/"reference";self.reference.mkdir()
        self.file=self.workspace/"demo.txt";self.file.write_text("original")
        (self.reference/"readonly.txt").write_text("reference")
        f.PERMISSIONS_FILE.write_text(json.dumps({"workspace":["read","write"],"workspace/reference":["read"]}))
    def create(self, **kw):
        return c.command(cmd("create",data=spec(**kw)))
    def items(self, a="2026-03-01",b="2026-03-25"):return c.list_events(dt(a),dt(b))["items"]
    def assert_status(self, status, fn, *args):
        with self.assertRaises(HTTPException) as e:fn(*args)
        self.assertEqual(e.exception.status_code,status)
    def test_dst_weekly_and_gap(self):
        self.create(timezone="America/New_York",repeat="weekly")
        items=self.items()
        self.assertEqual([x["start_time"][11:16] for x in items],["14:00","13:00","13:00","13:00"])
        instant,shifted=c.wall("2026-03-08T02:30","America/New_York")
        self.assertTrue(shifted);self.assertEqual(instant.hour,7)
    def test_overnight_and_clash(self):
        self.create(a="2026-03-02T23:00",b="2026-03-03T02:00",timezone="UTC")
        self.create(a="2026-03-03T01:00",b="2026-03-03T03:00",timezone="UTC")
        self.assertEqual(len(self.items("2026-03-03","2026-03-04")),2)
        self.assertTrue(all(x["clash"] for x in self.items()))
    def test_idempotency_exception_and_undo(self):
        req=cmd("create",data=spec(repeat="weekly",timezone="UTC"))
        result=c.command(req);self.assertEqual(result,c.command(req))
        rid=result["event_id"]
        edit=c.command(cmd("edit",event_id=rid,version=1,occurrence=1,scope="one",data=spec(a="2026-03-09T12:00",b="2026-03-09T13:00",timezone="UTC")))
        self.assertTrue(self.items()[1]["exception"])
        self.assertEqual(self.items()[1]["start_time"][11:16],"12:00")
        self.assert_status(409,c.command,cmd("skip",event_id=rid,version=1,occurrence=2))
        c.command(cmd("undo",undo_id=edit["undo_id"]))
        self.assertEqual(self.items()[1]["start_time"][11:16],"09:00")
    def test_following_split_and_undo(self):
        rid=self.create(repeat="weekly",timezone="UTC")["event_id"]
        change=c.command(cmd("edit",event_id=rid,version=1,occurrence=1,scope="following",data=spec(a="2026-03-09T11:00",b="2026-03-09T12:00",repeat="weekly",timezone="UTC")))
        self.assertEqual([x["start_time"][11:16] for x in self.items()],["09:00","11:00","11:00","11:00"])
        c.command(cmd("undo",undo_id=change["undo_id"]))
        self.assertEqual(len({x["id"] for x in self.items()}),1)
    def test_parse(self):
        r=c.interpret(c.Phrase(phrase="tomorrow 9am",timezone="Asia/Kolkata"))
        self.assertTrue(r["local"].endswith("09:00"))
        self.assert_status(422,c.interpret,c.Phrase(phrase="not a date"))
    def test_permissions_and_revoke(self):
        self.assertEqual(len(f.browse(str(self.workspace))["items"]),2)
        self.assertFalse(f.read_file(str(self.reference/"readonly.txt"))["write"])
        self.assert_status(403,f.write_file,f.FileEdit(path=str(self.reference/"readonly.txt"),content="bad",etag="a"*64))
        f.remove_folder(str(self.reference))
        self.assert_status(403,f.browse,str(self.reference))
        self.assertEqual(len(f.browse(str(self.workspace))["items"]),1)
        f.add_folder(f.FolderRule(path=str(self.reference)))
        self.assertEqual(len(f.browse(str(self.workspace))["items"]),2)
        self.assert_status(403,f.add_folder,f.FolderRule(path=str(self.root)))
    def test_traversal_and_symlink(self):
        secret=self.root/"secret.txt";secret.write_text("private")
        self.assert_status(403,f.read_file,str(self.workspace/".."/secret.name))
        link=self.workspace/"link.txt"
        try:link.symlink_to(secret)
        except OSError:return
        self.assert_status(403,f.read_file,str(link))
        self.assertNotIn("link.txt",[x["name"] for x in f.browse(str(self.workspace))["items"]])
    def test_file_etag(self):
        r=f.read_file(str(self.file))
        self.file.write_text("external")
        self.assert_status(409,f.write_file,f.FileEdit(path=str(self.file),content="edited",etag=r["etag"]))
        r=f.read_file(str(self.file));f.write_file(f.FileEdit(path=str(self.file),content="edited",etag=r["etag"]))
        self.assertEqual(self.file.read_text(),"edited")
if __name__=="__main__":unittest.main()
