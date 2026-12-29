"""Single-user safety rules; actor overrides only tighten the global tool policy."""
import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
from typing import Literal
import yaml
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field,model_validator
from app.operations import store

LOCK=RLock()
RULES_PATH=Path("safety_rules.yaml")
READ={"list_reminders","list_tasks","get_task","list_events","list_notes","read_workspace_file","list_workspace_files","search_knowledge","recall_preferences","find_preference"}
WRITE={"create_reminder","create_calendar_reminder","schedule_daily_briefing","cancel_reminder","create_task","update_task","complete_task","create_event","create_note","remember_preference"}
FORBIDDEN={"delete_task","write_workspace_file","execute_command","send_email"}
TOOLS=READ|WRITE|FORBIDDEN
LEVEL={"allow":0,"approval":1,"blocked":2}

class ActorRule(BaseModel):
    model_config=ConfigDict(extra="forbid")
    actor:str=Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")
    tool:str
    decision:Literal["allow","approval","blocked"]

class Rules(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    allow:list[str]=Field(max_length=50)
    approval:list[str]=Field(max_length=50)
    blocked:list[str]=Field(max_length=50)
    actor_rules:list[ActorRule]=Field(default_factory=list,max_length=200)
    max_daily_model_calls:int=Field(ge=1,le=10000)
    max_run_model_calls:int=Field(ge=1,le=100)
    max_run_tool_calls:int=Field(ge=1,le=100)
    approval_timeout_seconds:int=Field(ge=10,le=86400)
    file_reads_alert_threshold:int=Field(ge=1,le=10000)
    input_usd_per_million:float|None=Field(default=None,ge=0,le=1000000)
    output_usd_per_million:float|None=Field(default=None,ge=0,le=1000000)
    daily_cost_alert_usd:float=Field(ge=0.01,le=1000000)
    daily_spend_limit_usd:float|None=Field(default=None,ge=0.01,le=1000000)
    @model_validator(mode="after")
    def safety(self):
        all_tools=self.allow+self.approval+self.blocked
        if len(all_tools)!=len(set(all_tools)):raise ValueError("Each tool may occur in only one global rule")
        if not set(self.allow)<=READ:raise ValueError("Only known read tools may be automatically allowed")
        if not set(self.approval)<=READ|WRITE:raise ValueError("Prohibited or unknown tools cannot be approved")
        if not set(self.blocked)<=TOOLS:raise ValueError("Unknown tool; unknown tools are blocked by default")
        if self.max_run_model_calls>self.max_daily_model_calls:raise ValueError("Run limit cannot exceed daily limit")
        seen=set()
        for r in self.actor_rules:
            if r.tool not in READ|WRITE:raise ValueError("Unknown or prohibited actor tool")
            pair=(r.actor,r.tool)
            if pair in seen:raise ValueError("Duplicate actor rule")
            seen.add(pair)
            if LEVEL[r.decision]<LEVEL[global_decision(self.model_dump(),r.tool)]:raise ValueError("Actor rule cannot weaken global policy")
        return self

def global_decision(p,name):
    if name in FORBIDDEN or name not in TOOLS:return "blocked"
    if name in p.get("blocked",[]):return "blocked"
    if name in p.get("approval",[]):return "approval"
    if name in p.get("allow",[]) and name in READ:return "allow"
    return "blocked"

def decision(p,name,actor=None):
    mode=global_decision(p,name)
    # Composite routing receives the strictest explicit override.
    for r in p.get("actor_rules",[]):
        if r["tool"]==name and r["actor"] in (actor or "").split("+") and LEVEL[r["decision"]]>LEVEL[mode]:
            mode=r["decision"]
    return mode

def read():
    with LOCK:
        raw=RULES_PATH.read_bytes()
        data=Rules.model_validate(yaml.safe_load(raw)).model_dump()
        return {"rules":data,"etag":hashlib.sha256(raw).hexdigest(),"tools":sorted(TOOLS)}

def save(new,etag):
    with LOCK:
        if read()["etag"]!=etag:raise HTTPException(409,"Rules changed elsewhere; reload")
        payload=yaml.safe_dump(new.model_dump(),sort_keys=False,allow_unicode=True)
        tmp=None
        try:
            with NamedTemporaryFile(mode="w",encoding="utf-8",dir=RULES_PATH.resolve().parent,delete=False) as f:
                f.write(payload);tmp=f.name
            os.replace(tmp,RULES_PATH)
        finally:
            if tmp and os.path.exists(tmp):os.unlink(tmp)
        store.record("rules.updated",detail={"actor":"local_user"})
        return read()

def path_reason(name,args):
    if name not in {"read_workspace_file","list_workspace_files"}:return None
    from app.api import ui_files
    try:
        with ui_files.LOCK:ui_files.allowed(args.get("path",""),ui_files.read_rules())
    except (HTTPException,OSError,ValueError,TypeError):return "Outside current readable folder permissions"
    return None

def test_action(rules,actor,tool,args):
    mode=decision(rules,tool,actor)
    if mode=="blocked":return {"decision":mode,"reason":"Blocked by global or actor rule; unknown tools are denied"}
    # Test assistant capability too, but do not invoke any tool.
    from app.operations import supervisor
    if actor!="workflow":
        agents=supervisor.agent_map()
        if not all(x in agents for x in actor.split("+")) or not any(tool in agents[x] for x in actor.split("+")):
            return {"decision":"blocked","reason":"Assistant does not have this tool"}
    reason=path_reason(tool,args)
    if reason:return {"decision":"blocked","reason":reason}
    return {"decision":mode,"reason":"Current folder and actor restrictions pass; actual arguments and execution are checked again"}

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS ui_action_previews(
        run_id TEXT NOT NULL,call_id TEXT NOT NULL,actor TEXT NOT NULL,tool TEXT NOT NULL,
        state TEXT NOT NULL,decision TEXT NOT NULL,reason TEXT NOT NULL,args TEXT NOT NULL,
        dry INTEGER NOT NULL,stamp INTEGER NOT NULL,PRIMARY KEY(run_id,call_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS ui_outbound(
      id TEXT PRIMARY KEY,run_id TEXT NOT NULL,actor TEXT NOT NULL,provider TEXT,model TEXT,
      stamp INTEGER NOT NULL,metadata TEXT NOT NULL)""")

def record_plan(rid,key,agent,name,args,action,dry,mode,reason):
    with store.db() as c:
        schema(c)
        c.execute("INSERT OR REPLACE INTO ui_action_previews VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (rid,key,agent,name,action["status"],mode,reason,store.encode(args),int(dry),store.now()))
    store.record("policy."+action["status"],rid,{"actor":agent,"tool":name,"decision":mode,"rule":"global + actor + folder","reason":reason})
    if reason.startswith("Outside"):
        store.record("alert.denied_file_access",rid,{"actor":agent,"tool":name,"reason":reason})

def previews(rid):
    with store.db() as c:
        schema(c)
        return [{**dict(r),"args":json.loads(r["args"]),"dry":bool(r["dry"])} for r in c.execute("SELECT * FROM ui_action_previews WHERE run_id=? ORDER BY stamp,rowid",(rid,))]

def dry_run(rid):
    try:return bool(store.get_run(rid)["detail"].get("dry_run"))
    except LookupError:return False

def budget(c,rules,input_rate,output_rate):
    limit=rules.get("daily_spend_limit_usd")
    if limit is None:return
    if input_rate is None or output_rate is None:raise RuntimeError("Spending guard requires configured model rates")
    from decimal import Decimal
    rows=c.execute("SELECT estimated_usd FROM usage WHERE stamp>=?",(store.utc_day(),)).fetchall()
    if any(r[0] is None for r in rows):raise RuntimeError("Spending guard blocked: earlier costs are unknown or in progress")
    if sum((Decimal(str(r[0])) for r in rows),Decimal(0))>=Decimal(str(limit)):
        raise RuntimeError("Daily estimated spending limit reached")

def outbound(cid,rid,actor,provider,model,messages):
    from app.operations.privacy import TOKEN
    metadata={"message_count":len(messages),"characters":0,"masked_occurrences":0,"unique_placeholders":0,"roles":{}}
    tokens=set()
    for msg in messages:
        value=store.encode(getattr(msg,"content",""))
        role=str(getattr(msg,"type","unknown"))
        metadata["roles"][role]=metadata["roles"].get(role,0)+1
        metadata["characters"]+=len(value)
        found=TOKEN.findall(value);metadata["masked_occurrences"]+=len(found);tokens.update(found)
    metadata["unique_placeholders"]=len(tokens)
    with store.db() as c:
        schema(c);c.execute("INSERT OR REPLACE INTO ui_outbound VALUES(?,?,?,?,?,?,?)",(cid,rid,actor,provider,model,store.now(),store.encode(metadata)))
    store.record("privacy.outbound_attempt",rid,{"actor":actor,"call_id":cid,"masked_occurrences":metadata["masked_occurrences"]})

def outbound_list():
    with store.db() as c:
        schema(c);return [{**dict(r),"metadata":json.loads(r["metadata"])} for r in c.execute("SELECT * FROM ui_outbound ORDER BY stamp DESC,rowid DESC LIMIT 200")]

def redactions():
    with store.db() as c:
        return [dict(r) for r in c.execute("SELECT thread_id,token FROM pii ORDER BY rowid DESC LIMIT 500")]

def reveal(thread_id,token,confirmation):
    if confirmation!="REVEAL":raise HTTPException(422,"Type REVEAL exactly")
    with store.db() as c:
        r=c.execute("SELECT original FROM pii WHERE thread_id=? AND token=?",(thread_id,token)).fetchone()
    if not r:raise HTTPException(404,"Redaction not found")
    if re.match(r"(?i)(sk-ant-|AIza)",r[0]):raise HTTPException(403,"Credential-like values are not revealed by this screen")
    store.record("privacy.reveal",detail={"actor":"local_user","category":"redaction"})
    return {"original":r[0]}

def audit(q="",event="",offset=0,limit=500):
    def escaped(s):return "%"+s.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%"
    params=[];clauses=[]
    if q:
        clauses.append("(event LIKE ? ESCAPE '\\' OR run_id LIKE ? ESCAPE '\\' OR detail LIKE ? ESCAPE '\\')")
        params.extend([escaped(q)]*3)
    if event:
        clauses.append("event LIKE ? ESCAPE '\\'");params.append(escaped(event))
    where=" WHERE "+" AND ".join(clauses) if clauses else ""
    with store.db() as c:
        total=c.execute("SELECT COUNT(*) FROM audit"+where,params).fetchone()[0]
        rows=c.execute("SELECT * FROM audit"+where+" ORDER BY seq DESC LIMIT ? OFFSET ?",(*params,limit,offset)).fetchall()
    entries=[]
    for row in rows:
        d=dict(row);d["id"]=str(d["seq"]);d["detail"]=json.loads(d["detail"]);entries.append(d)
    return {"items":entries,"total":total,"offset":offset}
