import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException
from pydantic import BaseModel,ValidationError
from app.operations import ui_safety as s,ui_data as d,store,policy,privacy
from app.api import ui_files

class Args(BaseModel):
    title:str

class Tool:
    name="create_task"
    def __init__(self):self.count=0
    def get_input_schema(self):return Args
    def invoke(self,args):
        self.count+=1
        return {"id":"demo"}

class Tests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name).resolve()
        cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=self.root))
        self.rules=self.root/"safety_rules.yaml"
        self.rules.write_text(Path("safety_rules.yaml").read_text())
        self.folder=self.root/"workspace";self.folder.mkdir()
        self.permissions=self.root/"workspace_permissions.json"
        self.permissions.write_text(json.dumps({str(self.folder):["read"]}))
        self.tool=Tool()
        for mod,attr,value in [(store,"config",cfg),(d,"config",cfg),(s,"RULES_PATH",self.rules),(ui_files,"PERMISSIONS_FILE",self.permissions),(policy,"get_tools",lambda:{"create_task":self.tool})]:
            p=patch.object(mod,attr,value);p.start();self.addCleanup(p.stop)
    def plan(self,rid,key="x",dry=False):
        return policy.plan_action(rid,key,"tasks","create_task",{"title":"Study"},{"create_task"},dry)
    def test_rules_validation_and_conflict(self):
        doc=s.read();data=doc["rules"]
        self.assertEqual(s.decision(data,"send_email"),"blocked")
        data["allow"].append("create_task");data["approval"].remove("create_task")
        with self.assertRaises(ValidationError):s.Rules.model_validate(data)
        doc=s.read();data=doc["rules"]
        data["actor_rules"]=[{"actor":"tasks","tool":"create_task","decision":"blocked"}]
        s.save(s.Rules.model_validate(data),doc["etag"])
        self.assertEqual(policy.decision("create_task","tasks"),"blocked")
        with self.assertRaises(HTTPException):s.save(s.Rules.model_validate(data),doc["etag"])
    def test_dry_run_and_exact_approval(self):
        rid=store.new_run("chat","preview",{"dry_run":True})
        action=self.plan(rid)
        self.assertEqual(action["status"],"would_require_approval")
        self.assertTrue(s.previews(rid)[0]["dry"])
        self.assertEqual(policy.execute_action(rid,"tasks",{"tool":"create_task","status":"ready","args":{"title":"Study"}},{"create_task"})["status"],"dry_run")
        self.assertEqual(self.tool.count,0)
        normal=store.new_run("chat","normal",{})
        action=self.plan(normal);policy.decide(action["approval_id"],True)
        self.assertEqual(policy.execute_action(normal,"tasks",action,{"create_task"})["status"],"completed")
        policy.execute_action(normal,"tasks",action,{"create_task"})
        self.assertEqual(self.tool.count,1)
    def test_expiry_and_denial(self):
        rid=store.new_run("chat","normal",{})
        action=self.plan(rid);policy.decide(action["approval_id"],True)
        with store.db() as c:c.execute("UPDATE approvals SET deadline=0 WHERE id=?",(action["approval_id"],))
        self.assertEqual(policy.execute_action(rid,"tasks",action,{"create_task"})["status"],"expired")
        denied=self.plan(rid,"second");policy.decide(denied["approval_id"],False)
        self.assertEqual(policy.execute_action(rid,"tasks",denied,{"create_task"})["status"],"rejected")
        self.assertEqual(self.tool.count,0)
    def test_recheck_rule_after_approval(self):
        rid=store.new_run("chat","normal",{})
        action=self.plan(rid);policy.decide(action["approval_id"],True)
        doc=s.read();data=doc["rules"];data["actor_rules"]=[{"actor":"tasks","tool":"create_task","decision":"blocked"}]
        s.save(s.Rules.model_validate(data),doc["etag"])
        self.assertEqual(policy.execute_action(rid,"tasks",action,{"create_task"})["status"],"blocked")
        self.assertEqual(self.tool.count,0)
    def test_prompt_injection_and_file_guard(self):
        rid=store.new_run("chat","normal",{})
        action=policy.plan_action(rid,"x","email","send_email",{"recipient":"example@example.test"},{"send_email"})
        self.assertEqual(action["status"],"blocked")
        self.assertEqual(s.previews(rid)[0]["state"],"blocked")
        class FileArgs(BaseModel):
            path:str
        filetool=SimpleNamespace(name="read_workspace_file",get_input_schema=lambda:FileArgs)
        with patch.object(policy,"get_tools",return_value={"read_workspace_file":filetool}):
            action=policy.plan_action(rid,"file","knowledge","read_workspace_file",{"path":str(self.root/"private.txt")},{"read_workspace_file"})
        self.assertEqual(action["status"],"blocked")
        self.assertTrue(s.audit(event="alert.denied_file_access")["items"])
    def test_audit_search_and_integrity(self):
        store.record("demo",detail={"actor":"local_user"});self.assertEqual(s.audit("local_user")["total"],1)
        self.assertTrue(store.verify_audit()["valid"])
        with store.db() as c:c.execute("UPDATE audit SET detail='{}'")
        self.assertFalse(store.verify_audit()["valid"])
    def test_redaction_and_outbound(self):
        text=privacy.mask("t","Contact me at sample@example.test")
        item=s.redactions()[0]
        with self.assertRaises(HTTPException):s.reveal("t",item["token"],"wrong")
        self.assertEqual(s.reveal("t",item["token"],"REVEAL")["original"],"sample@example.test")
        s.outbound("call","run","general","gemini","test",[SimpleNamespace(content=text,type="human")])
        self.assertEqual(s.outbound_list()[0]["metadata"]["masked_occurrences"],1)
        self.assertNotIn("sample@example.test",str(s.outbound_list()))
    def test_budget_unknown_and_reached(self):
        r={"daily_spend_limit_usd":1}
        with store.db() as c:
            with self.assertRaises(RuntimeError):s.budget(c,r,None,1)
            s.budget(c,r,1,1)
            c.execute("INSERT INTO usage(id,run_id,agent,stamp,estimated_usd,status) VALUES('a','r','tasks',?,1,'completed')",(store.now(),))
            with self.assertRaises(RuntimeError):s.budget(c,r,1,1)
    def test_export_and_offline_erase(self):
        with sqlite3.connect(self.root/"assistant.db") as c:
            c.execute("CREATE TABLE tasks(id TEXT)")
            c.execute("INSERT INTO tasks VALUES('demo')")
        (self.root/"api_token").write_text("preserve")
        self.assertEqual(d.export_data()["data"]["assistant.db"]["tasks"][0]["id"],"demo")
        with self.assertRaises(HTTPException):d.prepare("erase",True)
        ticket=d.prepare("ERASE",True)["ticket"]
        self.assertTrue((self.root/"assistant.db").exists())
        with d.server_guard():
            with self.assertRaises(RuntimeError):d.erase(ticket,"ERASE")
        self.assertIn("assistant.db",d.erase(ticket,"ERASE"))
        self.assertTrue((self.root/"api_token").exists())
        with self.assertRaises(ValueError):d.erase(ticket,"ERASE")
