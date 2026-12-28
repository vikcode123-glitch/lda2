"""Inspect actual execution, safe dry-run replay/branches and durable lineage."""
import difflib
import json
import time
from functools import wraps
from fastapi import HTTPException
from app.operations import store,model_runtime

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS ui_run_lineage(
      child TEXT PRIMARY KEY,parent TEXT NOT NULL,mode TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS ui_run_preference(
      parent TEXT PRIMARY KEY,chosen TEXT NOT NULL)""")

def trace(name,fn):
    @wraps(fn)
    def node(state):
        rid=state.get("run_id");sid=store.identifier();start=time.monotonic()
        if rid:store.record("node.started",rid,{"node":name,"step_id":sid,"at_ms":int(time.time()*1000)})
        try:
            result=fn(state)
        except BaseException as e:
            if rid:store.record("node.interrupted" if type(e).__name__=="GraphInterrupt" else "node.failed",rid,{"node":name,"step_id":sid,"at_ms":int(time.time()*1000),"duration_ms":int((time.monotonic()-start)*1000),"error":type(e).__name__})
            raise
        if rid:store.record("node.completed",rid,{"node":name,"step_id":sid,"at_ms":int(time.time()*1000),"duration_ms":int((time.monotonic()-start)*1000)})
        return result
    return node

def run(rid):
    try:return store.get_run(rid)
    except LookupError:raise HTTPException(404,"Run not found")

def transcript(r):
    if r["kind"]!="chat":return {"prompt":None,"answer":None}
    from app.agents import graph
    from app.operations.privacy import unmask
    tid=r["thread_id"]
    state=graph.get_graph().get_state(graph.get_config(tid))
    messages=state.values.get("messages",[])
    found=False;prompt=None;out=[]
    for msg in messages:
        if getattr(msg,"type",None)=="human":
            if found:break
            if getattr(msg,"id",None)=="lumi-user-"+r["id"]:
                found=True;prompt=unmask(tid,graph.extract_text(msg))
        elif found and getattr(msg,"type",None)=="ai":
            # Intermediate tool-call messages are not final answers.
            if not getattr(msg,"tool_calls",[]):out.append(unmask(tid,graph.extract_text(msg)))
    return {"prompt":prompt,"answer":"\n".join(out) if found else None}

def details(rid):
    r=run(rid)
    events=[]
    for a in store.run_audit(rid):
        d=json.loads(a["detail"])
        events.append({"seq":a["seq"],"stamp":a["stamp"],"event":a["event"],"detail":d})
    intervals={}
    for a in events:
        d=a["detail"];sid=d.get("step_id")
        if sid and a["event"]=="node.started":intervals[sid]={"id":sid,"node":d["node"],"start":d["at_ms"],"end":None,"status":"running"}
        elif sid in intervals and a["event"].startswith("node."):
            intervals[sid].update(end=d["at_ms"],status=a["event"].split(".")[-1],duration_ms=d.get("duration_ms"),error=d.get("error"))
    steps=list(intervals.values())
    for s in steps:
        s["parallel_with"]=[x["id"] for x in steps if x["id"]!=s["id"] and s["end"] is not None and x["end"] is not None and s["start"]<x["end"] and x["start"]<s["end"]]
    with store.db() as c:
        schema(c)
        lineage=c.execute("SELECT * FROM ui_run_lineage WHERE child=?",(rid,)).fetchone()
        children=[dict(x) for x in c.execute("SELECT * FROM ui_run_lineage WHERE parent=?",(rid,))]
        preferred=c.execute("SELECT chosen FROM ui_run_preference WHERE parent=?",(rid,)).fetchone()
    return {**r,**transcript(r),"events":events,"steps":steps,"usage":model_runtime.report(rid),"lineage":dict(lineage) if lineage else None,"children":children,"preferred":preferred[0] if preferred else None}

def replay(rid,prompt=None):
    original=run(rid)
    if original["kind"]!="chat" or original["status"] in {"running","waiting_approval"}:raise HTTPException(409,"Only finished chat runs can be replayed")
    text=transcript(original)["prompt"] if prompt is None else prompt.strip()
    if not text or len(text)>4000:raise HTTPException(422,"Original input unavailable; enter a branch prompt")
    # Fresh preview checkpoint, no original mutations or approval decisions replayed.
    from app.agents import graph
    child=None;mode="replay" if prompt is None else "branch"
    try:
        for event in graph.stream_graph(text,store.identifier(),True,original["detail"].get("agent")):
            if event["type"]=="run":
                child=event["run_id"]
                with store.db() as c:
                    schema(c);c.execute("INSERT INTO ui_run_lineage VALUES(?,?,?)",(child,rid,mode))
        if not child:raise HTTPException(409,"No replay run created")
        return {"id":child}
    except HTTPException:raise
    except Exception:
        if child:return {"id":child}
        raise HTTPException(502,"Replay failed before a run was created")

def resume(rid):
    r=run(rid)
    if r["kind"]!="chat" or r["thread_id"].startswith("preview-"):raise HTTPException(409,"Only a regular chat checkpoint can resume")
    from app.agents import graph
    try:
        list(graph.resume_graph(r["thread_id"],expected_run_id=rid))
    except (LookupError,ValueError) as e:raise HTTPException(409,str(e))
    except Exception:raise HTTPException(409,"Cannot resume; check pending approvals and run state")
    return {"id":rid}

def compare(a,b):
    x=details(a);y=details(b)
    diff=list(difflib.unified_diff((x["answer"] or "").splitlines(),(y["answer"] or "").splitlines(),fromfile="A",tofile="B",lineterm=""))[:500]
    def sequence(r):return [s["node"]+":"+s["status"] for s in r["steps"]] or [e["event"] for e in r["events"]]
    return {"a":x,"b":y,"diff":diff,"step_diff":list(difflib.unified_diff(sequence(x),sequence(y),fromfile="A",tofile="B",lineterm=""))[:500]}

def prefer(parent,chosen):
    run(parent);run(chosen)
    with store.db() as c:
        schema(c)
        if chosen!=parent and not c.execute("SELECT 1 FROM ui_run_lineage WHERE child=? AND parent=?",(chosen,parent)).fetchone():raise HTTPException(422,"Choose original or its direct replay/branch")
        c.execute("INSERT OR REPLACE INTO ui_run_preference VALUES(?,?)",(parent,chosen))
    return {"chosen":chosen}
