import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException
from app.api import ui_records,ui_files
from app.operations import ui_memory as m,ui_artifacts as a,ui_runs as r,store

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.path=Path(t.name).resolve()
        cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=self.path))
        for module,attr,value in [(ui_records,"config",cfg),(store,"config",cfg),(ui_files,"PERMISSIONS_FILE",self.path/"workspace_permissions.json")]:
            p=patch.object(module,attr,value);p.start();self.addCleanup(p.stop)
        with sqlite3.connect(self.path/"assistant.db") as c:
            c.executescript("""CREATE TABLE memories(id TEXT PRIMARY KEY,key TEXT,value TEXT,source TEXT,confidence REAL,created_at TEXT,updated_at TEXT,version INTEGER,deleted_at TEXT);
            CREATE TABLE tasks(id TEXT PRIMARY KEY,title TEXT,description TEXT,status TEXT,due_date TEXT,priority TEXT,created_at TEXT,updated_at TEXT,version INTEGER,deleted_at TEXT);
            CREATE TABLE change_history(id TEXT PRIMARY KEY,entity_type TEXT,entity_id TEXT,version INTEGER,action TEXT,snapshot TEXT,source TEXT,created_at TEXT);""")
        self.folder=self.path/"knowledge";self.folder.mkdir()
        self.transcript=self.folder/"meeting.txt";self.transcript.write_text("Ahmed: Complete slides by Friday.\nOmar: Budget agreed.",encoding="utf-8")
        ui_files.PERMISSIONS_FILE.write_text(json.dumps({str(self.folder):["read"]}))
    def test_memory_conflict_merge_retrieval(self):
        x=m.save("language","Python");y=m.save("language","C++")
        self.assertTrue(all(i["conflict"] for i in m.list_memory()))
        self.assertEqual(len(m.recall("language")),2)
        self.assertTrue(all(i["uses"]==1 for i in m.list_memory()))
        m.merge(x["id"],1,y["id"],1,"Python and C++")
        self.assertEqual([i["value"] for i in m.recall()],["Python and C++"])
        self.assertEqual(m.list_memory(view="dropped")[0]["disposition"],"merged")
        self.assertEqual(m.provenance(y["id"])["origins"][-1]["source"],"user")
    def test_version_and_delete(self):
        x=m.save("name","Sam")
        m.edit(x["id"],1,"name","S")
        with self.assertRaises(HTTPException):m.delete(x["id"],1)
        m.delete(x["id"],2)
        self.assertEqual(m.recall("name"),[])
        self.assertEqual(m.list_memory(view="dropped")[0]["disposition"],"dropped")
    def test_historical_memory_turn_filter(self):
        msg=lambda type,**k:SimpleNamespace(type=type,**k)
        old=[msg("human"),msg("ai",tool_calls=[{"name":"find_preference"}]),msg("tool",name="find_preference"),msg("ai")]
        new=[msg("human"),msg("ai")]
        self.assertEqual(m.context_messages(old+new),new)
    def test_html_security(self):
        evil='<img src="https://evil.invalid/a" onerror="alert(1)"><script>bad()</script>'
        document=a.presentation_html({"title":evil,"slides":[{"title":evil,"bullets":[evil]}]})
        self.assertIn("default-src 'none'",document)
        self.assertNotIn("<script>",document)
        self.assertNotIn("<img",document)
        self.assertIn("&lt;script&gt;",document)
    def test_meeting_and_task_idempotency(self):
        payload={"summary":"Sample","decisions":["Budget agreed"],"actions":[{"title":"Slides","owner":"Ahmed","quote":"Complete slides by Friday."},{"title":"Fake","owner":"Omar","quote":"invented"}]}
        with patch.object(a,"model_json",return_value=payload):
            item=a.generate("meeting","",str(self.transcript))
        self.assertEqual(len(item["payload"]["actions"]),1)
        self.assertEqual(len(item["payload"]["speakers"]),2)
        first=a.task(item["id"],0);second=a.task(item["id"],0)
        self.assertEqual(first["id"],second["id"])
        ui_files.PERMISSIONS_FILE.write_text("{}")
        self.assertEqual(a.listing("meeting"),[])
        with self.assertRaises(HTTPException):a.get(item["id"])
    def test_email_save(self):
        with patch.object(a,"model_json",return_value={"subject":"Hello","body":"Draft"}):
            item=a.generate("email","test")
        edited=a.update(item["id"],{"subject":"Updated","body":"Review"})
        self.assertEqual(edited["payload"]["subject"],"Updated")
    def test_actual_timeline_and_preference(self):
        parent=store.new_run("artifact","",{});child=store.new_run("artifact","",{})
        self.assertEqual(r.trace("test",lambda state:{"ok":True})({"run_id":parent}),{"ok":True})
        def fail(state):raise ValueError("test")
        with self.assertRaises(ValueError):r.trace("error",fail)({"run_id":parent})
        store.set_run(parent,"completed");store.set_run(child,"completed")
        detail=r.details(parent)
        self.assertEqual([s["status"] for s in detail["steps"]],["completed","failed"])
        with self.assertRaises(HTTPException):r.prefer(parent,child)
        with store.db() as c:r.schema(c);c.execute("INSERT INTO ui_run_lineage VALUES(?,?,?)",(child,parent,"replay"))
        self.assertEqual(r.prefer(parent,child)["chosen"],child)
        self.assertEqual(r.details(parent)["preferred"],child)
        self.assertTrue(r.compare(parent,child)["step_diff"])
    def test_generate_failure_no_artifact(self):
        with patch.object(a,"model_json",side_effect=ValueError):
            with self.assertRaises(HTTPException):a.generate("email","test")
        self.assertEqual(a.listing("email"),[])

    def test_replay_fresh_preview_no_writes_requested(self):
        import sys
        from types import ModuleType
        parent=store.new_run("chat","original",{"agent":"tasks"})
        store.set_run(parent,"completed")
        child=store.new_run("chat","preview-test",{"dry_run":True})
        store.set_run(child,"completed")
        calls=[]
        def stream(prompt,thread,dry_run,agent):
            calls.append((prompt,thread,dry_run,agent))
            yield {"type":"run","run_id":child}
        module=ModuleType("app.agents")
        module.graph=SimpleNamespace(stream_graph=stream)
        with patch.dict(sys.modules,{"app.agents":module}),patch.object(r,"transcript",return_value={"prompt":"Create task","answer":None}):
            self.assertEqual(r.replay(parent)["id"],child)
        self.assertEqual(calls[0][0],"Create task")
        self.assertNotEqual(calls[0][1],"original")
        self.assertTrue(calls[0][2])
        with store.db() as c:
            r.schema(c)
            self.assertEqual(c.execute("SELECT mode FROM ui_run_lineage WHERE child=?",(child,)).fetchone()[0],"replay")
        store.set_run(parent,"waiting_approval")
        with self.assertRaises(HTTPException):r.replay(parent)
