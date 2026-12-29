"""Bounded persistent trigger polling; no arbitrary external connections."""
import asyncio
import hashlib
import json
import logging
from pathlib import Path
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field
from fastapi import HTTPException
from app.operations import store,ui_workflows as w

log=logging.getLogger(__name__)

class Trigger(BaseModel):
    model_config=ConfigDict(extra="forbid")
    workflow_id:str
    version:int=Field(ge=1)
    kind:Literal["schedule","file","inbox","calendar","workflow"]
    target:str=Field(default="",max_length=1000)
    interval_seconds:int=Field(default=60,ge=10,le=86400)
    enabled:bool=False

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS ui_workflow_triggers(id TEXT PRIMARY KEY,spec TEXT NOT NULL,state TEXT NOT NULL,last_error TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS ui_trigger_events(id TEXT PRIMARY KEY,kind TEXT NOT NULL,target TEXT NOT NULL,stamp INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS ui_trigger_claims(trigger_id TEXT,event_id TEXT,status TEXT,PRIMARY KEY(trigger_id,event_id))")

def file_stamp(path):
    from app.api import ui_files
    from app.operations import policy
    if policy.decision("read_workspace_file","workflow")!="allow":raise ValueError("File trigger requires automatic read permission")
    with ui_files.LOCK:
        p=ui_files.allowed(path,ui_files.read_rules())
        if not p.is_file():raise ValueError("Watch an existing permitted file")
        st=p.stat();return str(st.st_mtime_ns)+":"+str(st.st_size)

def calendar_stamp(target):
    from app.reminders.calendar_data import read_event,parse_event_start
    return int(parse_event_start(read_event(target)).timestamp())

def listing():
    with store.db() as c:
        schema(c);return [{"id":r["id"],**json.loads(r["spec"]),"state":json.loads(r["state"]),"last_error":r["last_error"]} for r in c.execute("SELECT * FROM ui_workflow_triggers ORDER BY id")]

def save(data):
    data=Trigger.model_validate(data)
    w.version(data.workflow_id,data.version)
    if data.kind=="workflow":
        if data.target==data.workflow_id:raise HTTPException(422,"Workflow cannot trigger itself")
        w.version(data.target)
    if data.kind=="inbox" and not data.target.strip():raise HTTPException(422,"Enter a local inbox name")
    if data.kind=="calendar":calendar_stamp(data.target)
    state={"next":store.now()+data.interval_seconds,"since":store.now()}
    with w.LOCK:
        if len(listing())>=50:raise HTTPException(409,"Trigger limit reached")
        if data.kind=="file":state["fingerprint"]=file_stamp(data.target)
        if data.enabled:
            with store.db() as c:
                w.schema(c)
                if not c.execute("SELECT 1 FROM ui_workflow_checks WHERE id=? AND version=?",(data.workflow_id,data.version)).fetchone():raise HTTPException(409,"Simulate the pinned workflow version first")
        # Disallow cycles in completion-trigger dependency graph, even disabled ones.
        if data.kind=="workflow":
            edges={}
            for t in listing():
                if t["kind"]=="workflow":edges.setdefault(t["target"],set()).add(t["workflow_id"])
            edges.setdefault(data.target,set()).add(data.workflow_id)
            pending=[data.workflow_id];seen=set()
            while pending:
                n=pending.pop()
                if n==data.target:raise HTTPException(422,"Completion trigger cycle")
                if n not in seen:seen.add(n);pending.extend(edges.get(n,()))
        tid=store.identifier()
        with store.db() as c:
            schema(c);c.execute("INSERT INTO ui_workflow_triggers VALUES(?,?,?,NULL)",(tid,store.encode(data.model_dump()),store.encode(state)))
        store.record("workflow.trigger_created",detail={"id":tid,"kind":data.kind})
        return next(t for t in listing() if t["id"]==tid)

def toggle(tid,enabled):
    with w.LOCK:
        t=next((t for t in listing() if t["id"]==tid),None)
        if not t:raise HTTPException(404,"Trigger not found")
        data=Trigger.model_validate({k:t[k] for k in Trigger.model_fields});data.enabled=enabled
        state={"next":store.now()+data.interval_seconds,"since":store.now()}
        if enabled:
            with store.db() as c:
                w.schema(c)
                if not c.execute("SELECT 1 FROM ui_workflow_checks WHERE id=? AND version=?",(data.workflow_id,data.version)).fetchone():raise HTTPException(409,"Simulate first")
            if data.kind=="file":state["fingerprint"]=file_stamp(data.target)
        with store.db() as c:
            c.execute("UPDATE ui_workflow_triggers SET spec=?,state=?,last_error=NULL WHERE id=?",(store.encode(data.model_dump()),store.encode(state),tid))
        return next(t for t in listing() if t["id"]==tid)

def inbox(target,item_id):
    # Explicit local inbox arrival API; no email provider is contacted.
    event=hashlib.sha256(store.encode(["inbox",target,item_id]).encode()).hexdigest()
    with store.db() as c:
        schema(c);c.execute("INSERT OR IGNORE INTO ui_trigger_events VALUES(?,?,?,?)",(event,"inbox",target,store.now()))
    return {"id":event}

def due(t):
    now=store.now();state=t["state"];kind=t["kind"]
    if kind=="schedule" and now>=state["next"]:
        event=str(state["next"]);state["next"]=now+t["interval_seconds"];return event
    if kind=="file":
        stamp=file_stamp(t["target"])
        if stamp!=state["fingerprint"]:
            state["fingerprint"]=stamp;return stamp
    if kind=="calendar":
        at=calendar_stamp(t["target"])
        if state["since"]<=at<=now:return t["target"]+":"+str(at)
    if kind in {"inbox","workflow"}:
        with store.db() as c:
            schema(c)
            if kind=="inbox":
                row=c.execute("SELECT id FROM ui_trigger_events e WHERE kind='inbox' AND target=? AND stamp>=? AND NOT EXISTS(SELECT 1 FROM ui_trigger_claims x WHERE x.trigger_id=? AND x.event_id=e.id) ORDER BY stamp,id LIMIT 1",(t["target"],state["since"],t["id"])).fetchone()
            else:
                row=c.execute("SELECT id FROM runs r WHERE kind='ui_workflow' AND thread_id=? AND status='completed' AND updated>=? AND json_extract(detail,'$.dry_run')=0 AND NOT EXISTS(SELECT 1 FROM ui_trigger_claims x WHERE x.trigger_id=? AND x.event_id=r.id) ORDER BY updated,id LIMIT 1",(t["target"],state["since"],t["id"])).fetchone()
            if row:return row[0]
    return None

def tick():
    for t in listing():
        if not t["enabled"]:continue
        with w.LOCK:
            # Recheck enabled state under same lock used by toggle.
            fresh=next((x for x in listing() if x["id"]==t["id"]),None)
            if not fresh or not fresh["enabled"]:continue
            t=fresh
            try:
                event=due(t)
                if event is None:continue
                with store.db() as c:
                    schema(c)
                    inserted=c.execute("INSERT OR IGNORE INTO ui_trigger_claims VALUES(?,?,'claimed')",(t["id"],event)).rowcount
                    c.execute("UPDATE ui_workflow_triggers SET state=?,last_error=NULL WHERE id=?",(store.encode(t["state"]),t["id"]))
                if not inserted:continue
                key="trigger:"+hashlib.sha256(store.encode([t["id"],event]).encode()).hexdigest()
                # A crash after claim is not retried automatically.
                status="started"
                try:w.run(t["workflow_id"],t["version"],{"trigger":{"kind":t["kind"],"target":t["target"],"event":event}},False,key)
                except Exception:status="failed";raise
                finally:
                    with store.db() as c:c.execute("UPDATE ui_trigger_claims SET status=? WHERE trigger_id=? AND event_id=?",(status,t["id"],event))
            except Exception as e:
                with store.db() as c:c.execute("UPDATE ui_workflow_triggers SET last_error=? WHERE id=?",(type(e).__name__,t["id"]))
                log.warning("Workflow trigger %s failed: %s",t["id"],type(e).__name__)

class Scheduler:
    def __init__(self):self.task=None;self.stop_event=None
    async def start(self):
        await asyncio.to_thread(w.recover)
        self.stop_event=asyncio.Event()
        self.task=asyncio.create_task(self.loop())
    async def loop(self):
        while not self.stop_event.is_set():
            try:await asyncio.to_thread(tick)
            except Exception:log.exception("Workflow trigger poll failed")
            try:await asyncio.wait_for(self.stop_event.wait(),timeout=5)
            except asyncio.TimeoutError:pass
    async def stop(self):
        if self.task:
            self.stop_event.set();await self.task;self.task=None
scheduler=Scheduler()
