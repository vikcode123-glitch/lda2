import json
import sys
from datetime import datetime,timezone
from contextlib import nullcontext
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from pydantic import BaseModel
from fastapi import HTTPException
from app.operations import store,policy,ui_safety,ui_workflows as w,ui_routing as r,ui_triggers as t,supervisor
from app.api import ui_files

class Args(BaseModel):
    title:str

class Tool:
    name="create_task"
    def __init__(self):self.count=0
    def get_input_schema(self):return Args
    def invoke(self,args):
        self.count+=1
        return {"id":str(self.count),"title":args["title"]}

def node(id,kind,config=None):
    return {"id":id,"kind":kind,"label":id,"config":config or {}}

def chain(*nodes):
    return {"name":"Test workflow","nodes":[node("start","trigger"),*nodes,node("end","end")],
      "edges":[{"source":a,"target":b} for a,b in zip(["start",*[n["id"] for n in nodes]],[*[n["id"] for n in nodes],"end"])]}

def task(id="task",**extra):return node(id,"assistant",{"assistant":"tasks","tool":"create_task","args":{"title":"Study"},**extra})

class Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        self.rules=self.root/"rules.yaml";self.rules.write_text(Path("safety_rules.yaml").read_text())
        self.folder=self.root/"allowed";self.folder.mkdir();self.other=self.root/"other";self.other.mkdir()
        self.permissions=self.root/"permissions.json";self.permissions.write_text(json.dumps({str(self.folder):["read"],str(self.other):["read"]}))
        self.tool=Tool();self.cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=self.root))
        for mod,attr,val in [(store,"config",self.cfg),(ui_safety,"RULES_PATH",self.rules),(ui_files,"PERMISSIONS_FILE",self.permissions),(policy,"get_tools",lambda:{"create_task":self.tool})]:
            p=patch.object(mod,attr,val);p.start();self.addCleanup(p.stop)
    def save(self,spec):return w.save(spec)
    def simulate(self,doc,key="sim",inputs=None):
        return w.run(doc["id"],doc["version"],inputs or {},True,key)
    def execute(self,doc,key="real",inputs=None):
        return w.run(doc["id"],doc["version"],inputs or {},False,key)
    def approve(self,run,approve=True):
        a=policy.approvals(run["id"],"pending");self.assertEqual(len(a),1)
        policy.decide(a[0]["id"],approve);return w.advance(run["id"])
    def test_cycle_and_missing_edges(self):
        spec=chain(node("a","variable",{"name":"x","value":1}))
        spec["edges"][-1]["target"]="a"
        self.assertTrue(any("Cycle" in e["message"] for e in w.check(spec)))
        with self.assertRaises(HTTPException):self.save(spec)
    def test_versions_and_restore(self):
        d=self.save(chain());spec=chain();spec["name"]="Changed"
        d2=w.save(spec,d["id"],1);self.assertEqual(d2["version"],2)
        with self.assertRaises(HTTPException):w.save(spec,d["id"],1)
        d3=w.restore(d["id"],1,2);self.assertEqual(d3["version"],3);self.assertEqual(d3["spec"],d["spec"])
    def test_simulate_before_execution_and_idempotency(self):
        d=self.save(chain(task()))
        with self.assertRaises(HTTPException):self.execute(d)
        sim=self.simulate(d);self.assertEqual(sim["status"],"completed");self.assertEqual(self.tool.count,0)
        a=self.execute(d);self.assertEqual(a["status"],"waiting_approval")
        b=self.approve(a);self.assertEqual(b["status"],"completed");self.assertEqual(self.tool.count,1)
        self.assertEqual(self.execute(d)["id"],a["id"]);self.assertEqual(self.tool.count,1)
        with self.assertRaises(HTTPException):self.execute(d,inputs={"changed":True})
    def test_condition_and_loop(self):
        spec=chain(node("v","variable",{"name":"x","value":True}),node("c","condition",{"left":"$vars.x","equals":True}),node("l","loop",{"assistant":"tasks","tool":"create_task","args":{"title":"Study"},"count":2}))
        spec["edges"][2]["branch"]="true";spec["edges"].append({"source":"c","target":"end","branch":"false"})
        d=self.save(spec);sim=self.simulate(d)
        self.assertEqual(sim["status"],"completed")
        self.assertEqual([x["iteration"] for x in sim["detail"]["steps"] if x["node"]=="l"],[1,2])
        real=self.execute(d);real=self.approve(real);real=self.approve(real)
        self.assertEqual(real["status"],"completed");self.assertEqual(self.tool.count,2)
    def test_gate_deny_and_rollback_variable(self):
        d=self.save(chain(node("v","variable",{"name":"x","value":"sample"}),node("a","approval",{"message":"Continue?"}),task()))
        self.simulate(d);run=self.execute(d);failed=self.approve(run,False)
        self.assertEqual(failed["status"],"failed")
        self.assertEqual(failed["detail"]["frames"][0]["vars"],{})
        self.assertEqual(failed["detail"]["compensation"][0]["status"],"restored")
        self.assertEqual(self.tool.count,0)
    def test_gate_approve_and_tool_denied(self):
        d=self.save(chain(node("a","approval",{"message":"Continue?"}),task()))
        self.simulate(d);a=self.execute(d);b=self.approve(a);self.assertEqual(b["status"],"waiting_approval")
        b=self.approve(b,False);self.assertEqual(b["status"],"failed");self.assertEqual(self.tool.count,0)
    def test_subworkflow_version_pinned(self):
        child=self.save(chain(node("v","variable",{"name":"x","value":1})))
        parent=self.save(chain(node("sub","subworkflow",{"workflow_id":child["id"],"version":1})))
        w.save(chain(node("v","variable",{"name":"x","value":2})),child["id"],1)
        sim=self.simulate(parent);self.assertEqual(sim["status"],"completed")
        self.assertEqual(next(s for s in sim["detail"]["steps"] if s["node"]=="sub")["result"]["result"]["variables"]["x"],1)
    def test_deferred_tool_output_preview(self):
        d=self.save(chain(task(),task("next",args={"title":"$results.task.result.title"})))
        sim=self.simulate(d);self.assertEqual(sim["status"],"completed");self.assertTrue(sim["detail"]["preview_incomplete"])
        self.assertEqual(self.tool.count,0)
    def test_disable_rechecked_after_approval(self):
        d=self.save(chain(task()));self.simulate(d);run=self.execute(d)
        r.switch("create_task",False)
        result=self.approve(run);self.assertEqual(result["status"],"failed");self.assertEqual(self.tool.count,0)
    def test_plugin_scope_and_route(self):
        r.save_plugin("plugin-study",str(self.folder),True)
        self.assertIn("plugin-study",supervisor.agent_map())
        self.assertFalse(r.plugin_scope("plugin-study","read_workspace_file",{"path":str(self.folder/"a.txt")}))
        self.assertTrue(r.plugin_scope("plugin-study","read_workspace_file",{"path":str(self.other/"a.txt")}))
        self.assertTrue(r.explain("send an email")["none_fits"])
        self.assertEqual(r.explain("list tasks and calendar")["assistants"],["tasks","calendar"])
        supervisor.correct("list tasks","notes")
        self.assertEqual(supervisor.route("list tasks"),"notes")
    def test_scheduler_inbox_once(self):
        d=self.save(chain());self.simulate(d)
        trigger=t.save({"workflow_id":d["id"],"version":1,"kind":"inbox","target":"local","enabled":True})
        t.inbox("local","item-1");t.tick();t.inbox("local","item-1");t.tick()
        runs=w.history(d["id"]);self.assertEqual(len([r for r in runs if not r["detail"]["dry_run"]]),1)
        t.toggle(trigger["id"],False)
        t.inbox("local","item-2");t.tick()
        self.assertEqual(len(w.history(d["id"])),2)
    def test_trigger_cycle(self):
        a=self.save(chain());b=self.save(chain())
        t.save({"workflow_id":a["id"],"version":1,"kind":"workflow","target":b["id"]})
        with self.assertRaises(HTTPException):t.save({"workflow_id":b["id"],"version":1,"kind":"workflow","target":a["id"]})
    def test_schedule_and_file_poll(self):
        d=self.save(chain());self.simulate(d)
        schedule=t.save({"workflow_id":d["id"],"version":1,"kind":"schedule","interval_seconds":10,"enabled":True})
        with patch.object(store,"now",return_value=schedule["state"]["next"]):t.tick();t.tick()
        self.assertEqual(len(w.history(d["id"])),2)
        f=self.folder/"test.txt";f.write_text("one")
        watch=t.save({"workflow_id":d["id"],"version":1,"kind":"file","target":str(f),"enabled":True})
        f.write_text("updated");t.tick();t.tick()
        self.assertEqual(len(w.history(d["id"])),3)
    def test_recovery_never_reexecutes(self):
        d=self.save(chain())
        rid=store.new_run("ui_workflow",d["id"],{"dry_run":False})
        w.recover()
        self.assertEqual(store.get_run(rid)["status"],"interrupted")
        self.assertEqual(w.advance(rid)["status"],"interrupted")
    def test_compensation_only_unchanged_created_record(self):
        old={"id":"fresh","version":1,"created_at":datetime.now(timezone.utc).isoformat(),"deleted_at":None,"title":"Study"}
        records={"fresh":dict(old),"changed":dict(old,id="changed",version=2)}
        deleted=[]
        class Repo:
            def __init__(self,*args):pass
            def get(self,rid):return records[rid]
            def delete(self,rid,expected_version,source):
                self.assert_equal=expected_version==records[rid]["version"]
                if not self.assert_equal:raise ValueError("version")
                deleted.append(rid);records[rid]["deleted_at"]="now"
        with patch.dict(sys.modules,{"app.db.database":SimpleNamespace(SessionLocal=lambda:nullcontext(None)),"app.db.repository":SimpleNamespace(Repository=Repo,snapshot=lambda r:dict(r))}),patch.object(w,"reversible",return_value=(object,object)):
            self.assertIsNone(w.proof("create_task",{"result":dict(old,duplicate=True)},datetime(2000,1,1,tzinfo=timezone.utc)))
            self.assertIsNotNone(w.proof("create_task",{"result":old},datetime(2000,1,1,tzinfo=timezone.utc)))
            d=self.save(chain())
            steps=[{"node":"first","reversible":{"tool":"create_task","snapshot":old}},{"node":"second","reversible":{"tool":"create_task","snapshot":dict(old,id="changed")}}]
            rid=store.new_run("ui_workflow",d["id"],{"dry_run":False,"steps":steps,"compensation":[]})
            store.set_run(rid,"failed")
            result=w.compensate(rid,"ROLLBACK")
            self.assertEqual(deleted,["fresh"])
            self.assertEqual([e["status"] for e in result["detail"]["compensation"]],["conflict","compensated"])
            w.compensate(rid,"ROLLBACK");self.assertEqual(deleted,["fresh"])
    def test_calendar_and_completion_triggers(self):
        d=self.save(chain());self.simulate(d)
        with patch.object(t,"calendar_stamp",return_value=100),patch.object(store,"now",return_value=100):
            cal=t.save({"workflow_id":d["id"],"version":1,"kind":"calendar","target":"event-1","enabled":True})
            t.tick();t.tick();t.toggle(cal["id"],False)
        self.assertEqual(len(w.history(d["id"])),2)
        child=self.save(chain());self.simulate(child,key="child-sim")
        t.save({"workflow_id":child["id"],"version":1,"kind":"workflow","target":d["id"],"enabled":True})
        self.execute(d,key="completion")
        t.tick();t.tick()
        self.assertEqual(len([r for r in w.history(child["id"]) if not r["detail"]["dry_run"]]),1)
    def test_compensation_confirmation_and_no_arbitrary_id(self):
        d=self.save(chain());rid=store.new_run("ui_workflow",d["id"],{"dry_run":False,"steps":[],"compensation":[]})
        store.set_run(rid,"failed")
        with self.assertRaises(HTTPException):w.compensate(rid,"yes")
        self.assertEqual(w.compensate(rid,"ROLLBACK")["detail"]["compensation"],[])

if __name__=="__main__":unittest.main()
