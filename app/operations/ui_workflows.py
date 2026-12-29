"""Versioned DAG interpreter. All actual tools pass through the existing M8 policy."""
import copy
import json
import re
from datetime import datetime,timezone
from threading import RLock
from typing import Literal,Any
from pydantic import BaseModel,ConfigDict,Field
from fastapi import HTTPException
from app.operations import store,policy,supervisor,ui_safety
from app.operations.workflows import resolve

LOCK=RLock()
MAX_STEPS=100
KINDS=("trigger","assistant","variable","condition","loop","approval","subworkflow","end")

class Node(BaseModel):
    model_config=ConfigDict(extra="forbid")
    id:str=Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_-]{0,39}$")
    kind:Literal["trigger","assistant","variable","condition","loop","approval","subworkflow","end"]
    label:str=Field(min_length=1,max_length=100)
    config:dict=Field(default_factory=dict)

class Edge(BaseModel):
    model_config=ConfigDict(extra="forbid")
    source:str
    target:str
    branch:Literal["next","true","false"]="next"

class Spec(BaseModel):
    model_config=ConfigDict(extra="forbid")
    name:str=Field(min_length=1,max_length=200)
    nodes:list[Node]=Field(min_length=1,max_length=30)
    edges:list[Edge]=Field(max_length=60)

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS ui_workflows(id TEXT PRIMARY KEY,name TEXT NOT NULL,version INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS ui_workflow_versions(id TEXT,version INTEGER,spec TEXT NOT NULL,stamp INTEGER NOT NULL,PRIMARY KEY(id,version))")
    c.execute("CREATE TABLE IF NOT EXISTS ui_workflow_checks(id TEXT,version INTEGER,digest TEXT,PRIMARY KEY(id,version))")
    c.execute("CREATE TABLE IF NOT EXISTS ui_workflow_starts(key TEXT PRIMARY KEY,run_id TEXT NOT NULL)")

def version(wid,ver=None):
    with store.db() as c:
        schema(c)
        head=c.execute("SELECT * FROM ui_workflows WHERE id=?",(wid,)).fetchone()
        if not head:raise HTTPException(404,"Workflow not found")
        row=c.execute("SELECT * FROM ui_workflow_versions WHERE id=? AND version=?",(wid,ver if ver is not None else head["version"])).fetchone()
        if not row:raise HTTPException(404,"Version not found")
        return {"id":wid,"version":row["version"],"spec":json.loads(row["spec"]),"stamp":row["stamp"]}

def versions(wid):
    version(wid)
    with store.db() as c:
        return [dict(x) for x in c.execute("SELECT version,stamp FROM ui_workflow_versions WHERE id=? ORDER BY version DESC",(wid,))]

def listing():
    with store.db() as c:
        schema(c);return [dict(x) for x in c.execute("SELECT * FROM ui_workflows ORDER BY name,id")]

def check(spec,stack=(),depth=0):
    spec=Spec.model_validate(spec)
    errors=[]
    def fail(n,m):errors.append({"node":n,"message":m})
    if len(store.encode(spec.model_dump()).encode())>150000:fail(None,"Workflow exceeds size limit")
    nodes={n.id:n for n in spec.nodes}
    if len(nodes)!=len(spec.nodes):fail(None,"Duplicate node IDs")
    starts=[n.id for n in spec.nodes if n.kind=="trigger"]
    if len(starts)!=1:fail(None,"Exactly one trigger node required")
    if not any(n.kind=="end" for n in spec.nodes):fail(None,"At least one end node required")
    out={n:[] for n in nodes}
    for e in spec.edges:
        if e.source not in nodes or e.target not in nodes:fail(e.source,"Connection endpoint missing");continue
        out[e.source].append(e)
        if nodes[e.target].kind=="trigger":fail(e.target,"Trigger cannot have incoming connections")
    for n in spec.nodes:
        branches=sorted(e.branch for e in out[n.id])
        wanted=[] if n.kind=="end" else ["false","true"] if n.kind=="condition" else ["next"]
        if branches!=wanted:fail(n.id,"Expected outgoing connections: "+(", ".join(wanted) or "none"))
        cfg=n.config
        if n.kind in {"assistant","loop"}:
            actor=cfg.get("assistant");tool=cfg.get("tool")
            if not isinstance(actor,str) or not isinstance(tool,str) or actor not in supervisor.agent_map() or tool not in supervisor.permitted(actor) or tool not in policy.get_tools() or policy.decision(tool,actor)=="blocked":
                fail(n.id,"Tool unavailable or outside assistant permissions")
            if not isinstance(cfg.get("args",{}),dict):fail(n.id,"Tool args must be an object")
            if n.kind=="loop" and (type(cfg.get("count")) is not int or not 1<=cfg["count"]<=5):fail(n.id,"Loop count must be 1–5")
        if n.kind=="variable" and (not isinstance(cfg.get("name"),str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,39}",cfg["name"]) or "value" not in cfg):fail(n.id,"Variable requires name and value")
        if n.kind=="condition" and (not isinstance(cfg.get("left"),str) or not cfg["left"].startswith("$") or "equals" not in cfg):fail(n.id,"Condition needs a $reference and equals value")
        if n.kind=="approval" and (not isinstance(cfg.get("message"),str) or not cfg["message"].strip() or len(cfg["message"])>1000):fail(n.id,"Approval needs a message")
        if n.kind=="subworkflow":
            try:
                if depth>=3:raise ValueError("Sub-workflow nesting limit")
                wid=cfg["workflow_id"];ver=cfg["version"]
                if not isinstance(wid,str) or type(ver) is not int or ver<1 or wid in stack:raise ValueError("Recursive or invalid sub-workflow")
                child=version(wid,ver)
                sub=check(child["spec"],stack+(wid,),depth+1)
                if sub:raise ValueError("Sub-workflow contains invalid steps")
            except (KeyError,HTTPException,ValueError,TypeError):fail(n.id,"Invalid, recursive or unavailable pinned sub-workflow")
    seen=set();visiting=set()
    def dfs(n):
        if n in visiting:fail(n,"Cycle detected; use a bounded Loop node instead");return
        if n in seen:return
        visiting.add(n)
        for e in out[n]:dfs(e.target)
        visiting.remove(n);seen.add(n)
    for n in starts:dfs(n)
    for n in nodes:
        if n not in seen:fail(n,"Unreachable from trigger")
    return errors

def save(spec,wid=None,expected=None):
    spec=Spec.model_validate(spec)
    with LOCK:
        errors=check(spec,(wid,) if wid else ())
        if errors:raise HTTPException(422,errors)
        with store.db() as c:
            schema(c);c.execute("BEGIN IMMEDIATE")
            if wid:
                row=c.execute("SELECT version FROM ui_workflows WHERE id=?",(wid,)).fetchone()
                if not row:raise HTTPException(404,"Workflow not found")
                if row[0]!=expected:raise HTTPException(409,"Workflow changed; reload the latest version")
                ver=expected+1;c.execute("UPDATE ui_workflows SET name=?,version=? WHERE id=?",(spec.name,ver,wid))
            else:
                wid=store.identifier();ver=1;c.execute("INSERT INTO ui_workflows VALUES(?,?,?)",(wid,spec.name,ver))
            c.execute("INSERT INTO ui_workflow_versions VALUES(?,?,?,?)",(wid,ver,store.encode(spec.model_dump()),store.now()))
        store.record("workflow.version_saved",detail={"workflow_id":wid,"version":ver})
        return version(wid,ver)

def restore(wid,ver,expected):
    return save(version(wid,ver)["spec"],wid,expected)

def frame(doc):
    return {"doc":doc,"cursor":next(n["id"] for n in doc["spec"]["nodes"] if n["kind"]=="trigger"),"iteration":1,"planned":None,"vars":{},"results":{}}

def next_node(f,branch="next"):
    f["cursor"]=next(e["target"] for e in f["doc"]["spec"]["edges"] if e["source"]==f["cursor"] and e["branch"]==branch)
    f["iteration"]=1;f["planned"]=None

def context(d,f):
    return {"input":d["inputs"],"vars":f["vars"],"results":f["results"],"iteration":f["iteration"]}

DEFERRED={"__lumi_preview__":"value requires real execution"}
def has_deferred(value):
    if value==DEFERRED:return True
    if isinstance(value,dict):return any(has_deferred(v) for v in value.values())
    if isinstance(value,list):return any(has_deferred(v) for v in value)
    return False

def preview_resolve(value,ctx,dry):
    if not dry:return resolve(value,ctx)
    if isinstance(value,str) and value.startswith("$"):
        try:return resolve(value,ctx)
        except ValueError as e:
            # Only missing runtime output references are deferred; invalid input still fails.
            if value.startswith("$results.") and str(e).startswith("Unknown variable"):return DEFERRED
            raise
    if isinstance(value,dict):return {k:preview_resolve(v,ctx,dry) for k,v in value.items()}
    if isinstance(value,list):return [preview_resolve(v,ctx,dry) for v in value]
    return value

def reversible(kind):
    # Only new records returned by known local creation tools; no arbitrary IDs or tools.
    from app.db.models import Task,Note,Event
    from app.db.schemas import TaskCreate,NoteCreate,EventCreate
    return {"create_task":(Task,TaskCreate),"create_note":(Note,NoteCreate),"create_event":(Event,EventCreate)}[kind]

def proof(tool,result,started):
    if tool not in {"create_task","create_note","create_event"}:return None
    value=result.get("result")
    if not isinstance(value,dict) or value.get("duplicate") or value.get("version")!=1:return None
    try:
        # The actual tool must return the full fresh record snapshot. Older/partial outputs
        # must not authorize deletion, nor may a reused task be compensated.
        created=datetime.fromisoformat(value["created_at"])
        if created.tzinfo is None or created<started:return None
        from app.db.database import SessionLocal
        from app.db.repository import Repository,snapshot
        model,sch=reversible(tool)
        with SessionLocal() as db:
            record=Repository(db,model,sch).get(value["id"]);snap=snapshot(record)
            if not all(k in value and value[k]==v for k,v in snap.items()):return None
            return {"tool":tool,"snapshot":snap}
    except Exception:return None

def compensate(rid,confirmation):
    # Explicit human action, not an AI tool. Only records proven to have been newly
    # created by this failed run can be soft-deleted; intervening edits block it.
    if confirmation!="ROLLBACK":raise HTTPException(422,"Type ROLLBACK to confirm")
    with LOCK:
        try:r=store.get_run(rid)
        except LookupError:raise HTTPException(404,"Run not found")
        if r["kind"]!="ui_workflow" or r["status"]!="failed" or r["detail"]["dry_run"]:raise HTTPException(409,"Only failed real workflows can compensate")
        d=r["detail"]
        for i in range(len(d["steps"])-1,-1,-1):
            step=d["steps"][i];receipt=step.get("reversible")
            if not receipt or any(x.get("step_index")==i and x["status"] in {"compensating","compensated","uncertain"} for x in d["compensation"]):continue
            entry={"node":step["node"],"step_index":i,"status":"compensating"}
            d["compensation"].append(entry);store.set_run(rid,"failed",d)
            try:
                from app.db.database import SessionLocal
                from app.db.repository import Repository,snapshot
                model,sch=reversible(receipt["tool"]);old=receipt["snapshot"]
                with SessionLocal() as db:
                    repo=Repository(db,model,sch)
                    current=repo.get(old["id"])
                    if snapshot(current)!=old:
                        entry.update(status="conflict",result="Record changed; not removed")
                    else:
                        repo.delete(old["id"],expected_version=old["version"],source="workflow_compensation")
                        entry.update(status="compensated",result="New record soft-deleted")
            except Exception as exc:entry.update(status="uncertain",result=type(exc).__name__)
            store.record("workflow.compensation",rid,{"node":step["node"],"status":entry["status"]})
            store.set_run(rid,"failed",d)
        return store.get_run(rid)

def rollback(d):
    # Persisted workflow-owned state is restored; no arbitrary record deletion.
    for f in d["frames"]:
        for key in list(f["vars"]):
            d["compensation"].append({"node":f["cursor"],"variable":key,"status":"restored","result":"Removed workflow-local value"})
        f["vars"].clear()
    # External actions can only be undone by a new, separately reviewed action.
    for step in reversed(d["steps"]):
        if step.get("side_effect"):d["compensation"].append({"node":step["node"],"status":"review_required" if step.get("reversible") else "manual_required","result":"Review rollback of newly created record" if step.get("reversible") else "Tool already executed; no safe automatic inverse registered"})
    d["rolled_back"]=True

def gate(rid,key,n,f,d):
    if d["dry_run"]:return {"status":"would_require_approval"}
    if not f["planned"]:
        f["planned"]={"approval_id":policy.make_approval(rid,key,"workflow","workflow_gate",{"message":n["config"]["message"],"node":n["id"],"workflow":f["doc"]["id"]})}
        store.set_run(rid,"running",d)
    policy.expiry()
    with store.db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT * FROM approvals WHERE id=? AND run_id=?",(f["planned"]["approval_id"],rid)).fetchone()
        if not row:return {"status":"blocked"}
        if row["status"]=="approved" and row["deadline"]>store.now():
            c.execute("UPDATE approvals SET status='completed',result=? WHERE id=?",(store.encode({"status":"completed"}),row["id"]))
            return {"status":"completed"}
        return {"status":row["status"]}

def finish_step(d,f,n,result,side_effect=False):
    f["results"][n["id"]]=result
    d["steps"].append({"node":n["id"],"label":n["label"],"workflow":f["doc"]["id"],"iteration":f["iteration"],"status":result["status"],"result":result,"side_effect":side_effect})

def run(wid,ver,inputs,dry=False,key=None):
    # Idempotency key required by UI/scheduler, never reuse to start another workflow.
    with LOCK:
        doc=version(wid,ver)
        errors=check(doc["spec"],(wid,))
        if errors:raise HTTPException(422,errors)
        if not isinstance(inputs,dict) or len(store.encode(inputs).encode())>50000:raise HTTPException(422,"Inputs must be a small JSON object")
        if key:
            with store.db() as c:
                schema(c);old=c.execute("SELECT run_id FROM ui_workflow_starts WHERE key=?",(key,)).fetchone()
            if old:
                r=store.get_run(old[0])
                if r["thread_id"]!=wid or r["detail"]["version"]!=ver or r["detail"]["dry_run"]!=dry or r["detail"]["inputs"]!=inputs:raise HTTPException(409,"Start key already used")
                return r
        with store.db() as c:
            schema(c)
            if not dry and not c.execute("SELECT 1 FROM ui_workflow_checks WHERE id=? AND version=?",(wid,ver)).fetchone():raise HTTPException(409,"Simulate this version successfully first")
            if not dry and c.execute("SELECT 1 FROM runs WHERE kind='ui_workflow' AND thread_id=? AND status IN ('running','waiting_approval')",(wid,)).fetchone():raise HTTPException(409,"Workflow already has an active run")
        d={"workflow_id":wid,"version":ver,"dry_run":dry,"inputs":inputs,"frames":[frame(doc)],"steps":[],"compensation":[],"tool_calls":0}
        rid=store.new_run("ui_workflow",wid,d)
        if key:
            with store.db() as c:
                schema(c);c.execute("INSERT INTO ui_workflow_starts VALUES(?,?)",(key,rid))
        return advance(rid,initial=True)

def advance(rid,initial=False):
    with LOCK:
        try:r=store.get_run(rid)
        except LookupError:raise HTTPException(404,"Run not found")
        if r["kind"]!="ui_workflow":raise HTTPException(400,"Not a graph workflow run")
        if r["status"] not in {"running","waiting_approval"}:return r
        d=r["detail"]
        if r["status"]=="running" and not initial:raise HTTPException(409,"Interrupted or active run; inspect history, never retry automatically")
        if policy.pending(rid):return r
        store.set_run(rid,"running",d)
        try:
            while d["frames"]:
                f=d["frames"][-1];n=next(n for n in f["doc"]["spec"]["nodes"] if n["id"]==f["cursor"]);kind=n["kind"];cfg=n["config"]
                key=str(len(d["steps"]))+"-"+n["id"]+"-"+str(f["iteration"])
                if len(d["steps"])>=MAX_STEPS:raise ValueError("Step limit reached")
                ctx=context(d,f);branch="next";effect=False;receipt=None
                if kind=="trigger":result={"status":"completed"}
                elif kind=="end":
                    result={"status":"completed","variables":copy.deepcopy(f["vars"])}
                    finish_step(d,f,n,result)
                    if len(d["frames"])==1:break
                    d["frames"].pop()
                    parent=d["frames"][-1];parent_node=next(x for x in parent["doc"]["spec"]["nodes"] if x["id"]==parent["cursor"])
                    finish_step(d,parent,parent_node,{"status":"completed","result":result})
                    next_node(parent);store.set_run(rid,"running",d);continue
                elif kind=="variable":
                    value=preview_resolve(cfg["value"],ctx,d["dry_run"]);f["vars"][cfg["name"]]=value;result={"status":"completed","result":value}
                elif kind=="condition":
                    left=preview_resolve(cfg["left"],ctx,d["dry_run"]);right=preview_resolve(cfg["equals"],ctx,d["dry_run"])
                    if d["dry_run"] and (has_deferred(left) or has_deferred(right)):
                        # No invented result or branch. Both branches were checked structurally.
                        finish_step(d,f,n,{"status":"deferred","reason":"Branch depends on real tool output; remaining steps structurally checked only"})
                        d["preview_incomplete"]=True
                        break
                    branch="true" if left==right else "false"
                    result={"status":"completed","branch":branch}
                elif kind=="subworkflow":
                    if len(d["frames"])>=4:raise ValueError("Sub-workflow depth limit")
                    d["frames"].append(frame(version(cfg["workflow_id"],cfg["version"])))
                    store.set_run(rid,"running",d);continue
                elif kind=="approval":
                    result=gate(rid,key,n,f,d)
                    if result["status"]=="pending":
                        store.set_run(rid,"waiting_approval",d);return store.get_run(rid)
                else:
                    actor=cfg["assistant"];tool=cfg["tool"];allowed=supervisor.permitted(actor)
                    if not f["planned"]:
                        if d["tool_calls"]>=policy.rules()["max_run_tool_calls"]:raise ValueError("Tool call limit reached")
                        d["tool_calls"]+=1
                        args=preview_resolve(cfg.get("args",{}),ctx,d["dry_run"])
                        if d["dry_run"] and has_deferred(args):
                            f["planned"]={"status":"deferred","tool":tool,"reason":"Arguments require real tool output; checked at execution"}
                            d["preview_incomplete"]=True
                        else:f["planned"]=policy.plan_action(rid,key,actor,tool,args,allowed,d["dry_run"])
                        store.set_run(rid,"running",d)
                    if policy.pending(rid):
                        store.set_run(rid,"waiting_approval",d);return store.get_run(rid)
                    if d["dry_run"]:result=f["planned"]
                    else:
                        started=datetime.now(timezone.utc)
                        result=policy.execute_action(rid,actor,f["planned"],allowed)
                        effect=result["status"]=="completed" and tool in ui_safety.WRITE
                        if effect:receipt=proof(tool,result,started)
                finish_step(d,f,n,result,effect)
                if receipt:d["steps"][-1]["reversible"]=receipt
                store.record("workflow.step",rid,{"node":n["id"],"status":result["status"],"kind":kind})
                if result["status"] not in {"completed","would_require_approval","would_execute","deferred"}:raise ValueError("Step did not complete: "+result["status"])
                if kind=="loop" and f["iteration"]<cfg["count"]:
                    f["iteration"]+=1;f["planned"]=None
                else:next_node(f,branch)
                store.set_run(rid,"running",d)
            if d["dry_run"]:
                with store.db() as c:
                    schema(c);c.execute("INSERT OR REPLACE INTO ui_workflow_checks VALUES(?,?,?)",(r["thread_id"],d["version"],"simulated"))
            store.set_run(rid,"completed",d)
        except Exception as exc:
            d["error"]=str(exc)[:300] if isinstance(exc,ValueError) else type(exc).__name__
            if d["frames"]:
                f=d["frames"][-1]
                d["failed_node"]=f["cursor"]
            if not d["dry_run"]:rollback(d)
            store.set_run(rid,"failed",d)
        return store.get_run(rid)

def history(wid=None):
    with store.db() as c:
        query="SELECT id,thread_id,status,created,updated,detail FROM runs WHERE kind='ui_workflow'"
        rows=c.execute(query+(" AND thread_id=?" if wid else "")+" ORDER BY created DESC LIMIT 100",(wid,) if wid else ()).fetchall()
    return [{**dict(r),"detail":json.loads(r["detail"])} for r in rows]


def recover():
    with LOCK:
        with store.db() as c:
            schema(c)
            rows=c.execute("SELECT id FROM runs WHERE kind='ui_workflow' AND status='running'").fetchall()
        for row in rows:
            rid=row["id"];r=store.get_run(rid);d=r["detail"]
            d["error"]="Interrupted before completion; inspect records. No automatic retry."
            with store.db() as c:
                c.execute("UPDATE approvals SET status='cancelled' WHERE run_id=? AND status IN ('pending','approved')",(rid,))
            store.set_run(rid,"interrupted",d)
