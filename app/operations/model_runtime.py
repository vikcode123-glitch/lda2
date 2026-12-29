"""Local model catalog and exact per-attempt accounting for chat runs."""
import json
import os
import re
import sqlite3
import time
from decimal import Decimal, localcontext
from importlib.util import find_spec
from threading import RLock

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Literal
from app.core.config import config
from app.operations import store, policy, chat_control, ui_safety, claude_gateway

LOCK = RLock()
LEGACY = "legacy"
SDK = {"gemini":"langchain_google_genai","anthropic":"langchain_anthropic","claude_gateway":"langchain_openai"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS ui_models(
 id TEXT PRIMARY KEY, spec TEXT NOT NULL, tested INTEGER, test_status TEXT, test_error TEXT);
CREATE TABLE IF NOT EXISTS ui_model_selection(
 key INTEGER PRIMARY KEY CHECK(key=1), primary_id TEXT NOT NULL, fallback_ids TEXT NOT NULL);
INSERT OR IGNORE INTO ui_model_selection VALUES(1,'legacy','[]');
CREATE TABLE IF NOT EXISTS ui_run_model_plan(run_id TEXT PRIMARY KEY,plan TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ui_model_attempts(
 id TEXT PRIMARY KEY, run_id TEXT NOT NULL, catalog_id TEXT NOT NULL, provider TEXT,
 model TEXT, input_rate TEXT, output_rate TEXT, cost TEXT, reason TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS ui_action_results(
 run_id TEXT NOT NULL, call_id TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(run_id,call_id));
"""

def schema(conn):
    conn.executescript(SCHEMA)

class ModelSpec(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    provider:Literal["gemini","anthropic","claude_gateway"]
    model:str=Field(min_length=1,max_length=120)
    input_rate:str|None=None
    output_rate:str|None=None
    context_window:int|None=Field(default=None,gt=0,le=100_000_000)
    price_source:str=Field(default="",max_length=250)
    @field_validator("model")
    @classmethod
    def model_id(cls,v,info):
        if info.data.get("provider")=="claude_gateway":
            return claude_gateway.validate_model(v)
        if not re.fullmatch(r"[A-Za-z0-9._:/-]+",v):raise ValueError("Use a provider model ID")
        return v
    @field_validator("input_rate","output_rate")
    @classmethod
    def rate(cls,v):
        if v is not None and not re.fullmatch(r"\d{1,6}(?:\.\d{1,6})?",v):
            raise ValueError("Use a nonnegative decimal USD per million tokens (up to six decimal places)")
        return v

def credential(provider):
    # Never expose or persist key values in the catalog.
    if provider=="claude_gateway":return claude_gateway.credential()
    names=("GEMINI_API_KEY","GOOGLE_API_KEY") if provider=="gemini" else ("ANTHROPIC_API_KEY","CLAUDE_API_KEY")
    dot=dotenv_values(".env",interpolate=False)
    for source in (os.environ,dot):
        for name in names:
            if source.get(name):return str(source[name]).strip()
    for name in names:
        value=getattr(config.settings,name.lower(),None)
        if hasattr(value,"get_secret_value"):value=value.get_secret_value()
        if value:return str(value).strip()
    return ""

def availability(spec):
    if not credential(spec["provider"]):return "Missing provider API key"
    try:
        if find_spec(SDK[spec["provider"]]) is None:return "Provider SDK is not installed"
    except (ImportError,ValueError):return "Provider SDK is not installed"
    return None

def selection():
    with store.db() as conn:
        schema(conn)
        row=conn.execute("SELECT * FROM ui_model_selection WHERE key=1").fetchone()
        return {"primary":row["primary_id"],"fallbacks":json.loads(row["fallback_ids"])}

def catalog():
    selected=selection()
    models=[{"id":LEGACY,"provider":"existing gateway","model":"Project default","input_rate":None,"output_rate":None,"context_window":None,"price_source":"","tested":None,"test_status":None,"test_error":None,"availability":None}]
    with store.db() as conn:
        schema(conn)
        for r in conn.execute("SELECT * FROM ui_models ORDER BY rowid"):
            spec=json.loads(r["spec"])
            models.append({**spec,"id":r["id"],"tested":r["tested"],"test_status":r["test_status"],"test_error":r["test_error"],"availability":availability(spec)})
    return {**selected,"models":models}

def add(spec:ModelSpec):
    obj=spec.model_dump()
    if (obj["input_rate"] is not None or obj["output_rate"] is not None) and not obj["price_source"]:
        raise ValueError("Provide a pricing source/date for entered rates")
    with store.db() as conn:
        schema(conn);conn.execute("BEGIN IMMEDIATE")
        for r in conn.execute("SELECT * FROM ui_models"):
            old=json.loads(r["spec"])
            if (old["provider"],old["model"])==(obj["provider"],obj["model"]):
                # Updating prices invalidates prior test; active selections remain usable.
                conn.execute("UPDATE ui_models SET spec=?,tested=NULL,test_status=NULL,test_error=NULL WHERE id=?",(store.encode(obj),r["id"]))
                return r["id"]
        rid=store.identifier()
        conn.execute("INSERT INTO ui_models(id,spec) VALUES(?,?)",(rid,store.encode(obj)))
        return rid

def get(mid):
    if mid==LEGACY:return {"id":LEGACY,"provider":None,"model":None,"input_rate":None,"output_rate":None}
    with store.db() as conn:
        schema(conn);r=conn.execute("SELECT * FROM ui_models WHERE id=?",(mid,)).fetchone()
    if not r:raise LookupError("Model not in local catalog")
    return {**json.loads(r["spec"]),"id":mid,"tested":r["tested"],"test_status":r["test_status"]}

def select(primary,fallbacks):
    ids=[primary,*fallbacks]
    if len(ids)!=len(set(ids)):raise ValueError("Default and fallback models must be distinct")
    with LOCK:
        for mid in ids:
            if mid==LEGACY:
                # Existing project configuration can always be restored.
                continue
            spec=get(mid)
            issue=availability(spec)
            if issue:raise ValueError(issue)
            if spec["test_status"]!="completed":raise ValueError("Test every configured model successfully before selecting it")
        with store.db() as conn:
            schema(conn)
            conn.execute("UPDATE ui_model_selection SET primary_id=?,fallback_ids=? WHERE key=1",(primary,store.encode(fallbacks)))
    return selection()

def build(spec, legacy_factory):
    if spec["id"]==LEGACY:return legacy_factory()
    issue=availability(spec)
    if issue:raise ValueError(issue)
    timeout=getattr(config.settings,"request_timeout",30)
    if spec["provider"]=="claude_gateway":
        return claude_gateway.build(spec["model"],timeout)
    key=credential(spec["provider"])
    if spec["provider"]=="gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=spec["model"],google_api_key=key,timeout=timeout,max_retries=0)
    from langchain_anthropic import ChatAnthropic
    return ChatAnthropic(model=spec["model"],api_key=key,timeout=timeout,max_retries=0)

def exact_cost(input_tokens,output_tokens,input_rate,output_rate):
    if any(x is None for x in (input_tokens,output_tokens,input_rate,output_rate)):return None
    if type(input_tokens) is not int or type(output_tokens) is not int or min(input_tokens,output_tokens)<0:return None
    with localcontext() as ctx:
        ctx.prec=50
        value=(Decimal(input_tokens)*Decimal(input_rate)+Decimal(output_tokens)*Decimal(output_rate))/Decimal(1000000)
        return format(value,"f")

def reserve(run_id,agent,spec,reason):
    rules=policy.rules();cid=store.identifier()
    with store.db() as conn:
        schema(conn);conn.execute("BEGIN IMMEDIATE")
        ui_safety.budget(conn,rules,spec.get("input_rate"),spec.get("output_rate"))
        if conn.execute("SELECT COUNT(*) FROM usage WHERE stamp>=?",(store.utc_day(),)).fetchone()[0]>=rules["max_daily_model_calls"]:
            raise RuntimeError("Daily model call limit reached")
        if conn.execute("SELECT COUNT(*) FROM usage WHERE run_id=?",(run_id,)).fetchone()[0]>=rules["max_run_model_calls"]:
            raise RuntimeError("Run model call limit reached")
        conn.execute("INSERT INTO usage(id,run_id,agent,stamp,status) VALUES(?,?,?,?,'running')",(cid,run_id,agent,store.now()))
        conn.execute("INSERT INTO ui_model_attempts(id,run_id,catalog_id,provider,model,input_rate,output_rate,reason) VALUES(?,?,?,?,?,?,?,?)",
            (cid,run_id,spec["id"],spec.get("provider"),spec.get("model"),spec.get("input_rate"),spec.get("output_rate"),reason))
    return cid

def safe_error(exc):
    # Provider exceptions often include API keys or request bodies. Never return raw exception text.
    name=type(exc).__name__
    code=getattr(exc,"status_code",None) or getattr(exc,"code",None)
    if callable(code):code=None
    return name+(f" (HTTP {code})" if type(code) is int and 100<=code<=599 else "")

class AttemptFailed(Exception):
    pass

def attempt(run_id,agent,spec,messages,tools,legacy_factory,reason):
    cid=reserve(run_id,agent,spec,reason)
    started=time.monotonic()
    try:
        model=build(spec,legacy_factory)
        if spec["id"]==LEGACY:
            name=getattr(model,"model_name",None) or getattr(model,"model",None)
            provider=getattr(model,"_llm_type",None)
            with store.db() as conn:
                conn.execute("UPDATE ui_model_attempts SET model=?,provider=? WHERE id=?",
                    (name if isinstance(name,str) else None,provider if isinstance(provider,str) else None,cid))
        if tools:model=model.bind_tools(tools)
        ui_safety.outbound(cid,run_id,agent,spec.get("provider"),spec.get("model"),messages)
        reply=model.invoke(messages)

    except Exception as exc:
        error=safe_error(exc)
        with store.db() as conn:
            conn.execute("UPDATE usage SET status='failed',latency_ms=? WHERE id=?",(int((time.monotonic()-started)*1000),cid))
            conn.execute("UPDATE ui_model_attempts SET error=? WHERE id=?",(error,cid))
        store.record("model.failed",run_id,{"agent":agent,"call_id":cid,"error":error})
        raise AttemptFailed(error) from exc

    usage=getattr(reply,"usage_metadata",None) or {}
    tokens=[usage.get("input_tokens"),usage.get("output_tokens")]
    tokens=[n if type(n) is int and 0<=n<=10**12 else None for n in tokens]
    cost=exact_cost(*tokens,spec.get("input_rate"),spec.get("output_rate"))
    with store.db() as conn:
        conn.execute("UPDATE usage SET input_tokens=?,output_tokens=?,estimated_usd=?,latency_ms=?,status='completed' WHERE id=?",(*tokens,float(cost) if cost is not None else None,int((time.monotonic()-started)*1000),cid))
        conn.execute("UPDATE ui_model_attempts SET cost=? WHERE id=?",(cost,cid))
    store.record("model.completed",run_id,{"agent":agent,"call_id":cid})
    total=store.report_usage()["estimated_usd"]
    if total is not None and total>=policy.rules()["daily_cost_alert_usd"]:store.record("alert.spend",run_id,{"known_estimated_usd":total})
    return reply

def run_plan(run_id):
    with store.db() as conn:
        schema(conn);conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT plan FROM ui_run_model_plan WHERE run_id=?",(run_id,)).fetchone()
        if row:return json.loads(row["plan"])
        selected=conn.execute("SELECT primary_id,fallback_ids FROM ui_model_selection WHERE key=1").fetchone()
        plan={"primary":selected["primary_id"],"fallbacks":json.loads(selected["fallback_ids"])}
        conn.execute("INSERT INTO ui_run_model_plan VALUES(?,?)",(run_id,store.encode(plan)))
        return plan

def chat_call(run_id,agent,messages,tools,legacy_factory):
    plan=run_plan(run_id)
    reason="Default model"
    for mid in [plan["primary"],*plan["fallbacks"]]:
        if chat_control.cancelled(run_id):raise RuntimeError("Run cancelled")
        spec=get(mid)
        # Limit reservation happens before provider invocation. Never bypass policy on fallback.
        try:return attempt(run_id,agent,spec,messages,tools,legacy_factory,reason)
        except AttemptFailed as exc:
            reason="Previous attempt failed: "+str(exc)
    raise ValueError("All configured model attempts failed. Review model attempts and provider configuration.")

def probe(mid,legacy_factory):
    from langchain_core.messages import HumanMessage
    with LOCK:
        spec=get(mid)
        if mid==LEGACY:raise ValueError("Existing gateway is restored without a new probe")
        issue=availability(spec)
        if issue:raise ValueError(issue)
        rid=store.new_run("model_probe","",{"model_id":mid})
        try:
            attempt(rid,"model_probe",spec,[HumanMessage(content="Reply with OK.")],[],legacy_factory,"User-requested availability test")
            status,error="completed",None
        except Exception as exc:
            status,error="failed",str(exc) if isinstance(exc,AttemptFailed) else safe_error(exc)
        store.set_run(rid,status)
        with store.db() as conn:
            schema(conn);conn.execute("UPDATE ui_models SET tested=?,test_status=?,test_error=? WHERE id=?",(store.now(),status,error,mid))
        return {"status":status,"error":error,"run_id":rid}

MUTATIONS={"create_task":"tasks","update_task":"tasks","complete_task":"tasks","create_event":"events","create_note":"notes","create_reminder":"reminders","create_calendar_reminder":"reminders","schedule_daily_briefing":"reminders","cancel_reminder":"reminders","remember_preference":None}
FIELDS={"id","title","description","status","priority","due_date","start_time","end_time","version","duplicate","deleted_at","next_at","repeat_rule","timezone","kind","key","message","content"}
def safe_fields(obj):
    if not isinstance(obj,dict):return {}
    return {k:v for k,v in obj.items() if k in FIELDS and (v is None or isinstance(v,(str,int,bool))) and (not isinstance(v,str) or len(v)<=500)}

def snapshot(kind,rid):
    if kind not in {"tasks","notes","events"} or not isinstance(rid,str):return {}
    path=config.settings.data_dir/"assistant.db"
    if not path.is_file():return {}
    try:
        conn=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)
        conn.row_factory=sqlite3.Row
        try:
            r=conn.execute("SELECT * FROM "+kind+" WHERE id=?",(rid,)).fetchone()
            return safe_fields(dict(r)) if r else {}
        finally:conn.close()
    except (OSError,sqlite3.Error,ValueError):return {}

def before_action(action):
    tool=action["tool"];args=action.get("args") or {}
    if tool not in {"update_task","complete_task"}:return {}
    return snapshot("tasks",args.get("task_id") or args.get("id") or args.get("record_id"))

def action_result(run_id,action,result,before=None):
    tool=action["tool"]
    if tool not in MUTATIONS:return
    obj=result.get("result")
    if isinstance(obj,str):
        try:obj=json.loads(obj)
        except ValueError:obj=None
    if isinstance(obj,dict):
        for key in ("task","event","note","reminder","record"):
            if isinstance(obj.get(key),dict):
                obj={**obj,**obj[key]};break
    fields=safe_fields(obj)
    args=action.get("args") or {}
    rid=fields.get("id")
    if not rid and isinstance(obj,dict):rid=obj.get("task_id") or obj.get("event_id") or obj.get("reminder_id")
    if not rid and before:rid=before.get("id")
    if not isinstance(rid,str) or not re.fullmatch(r"[\w-]{1,100}",rid):rid=None
    actual=snapshot(MUTATIONS[tool],rid) if rid and result.get("status")=="completed" else {}
    changed={k:{"before":before.get(k),"after":actual.get(k)} for k in actual if before and before.get(k)!=actual.get(k)}
    requested={**safe_fields(args),**safe_fields(args.get("changes"))}
    item={"tool":tool,"status":result.get("status","unknown"),"requested":requested,"result":{**actual,**fields},
          "changed":changed,"record_id":rid if result.get("status")=="completed" else None,"kind":MUTATIONS[tool]}
    # Preserve real execution outcomes; never infer success or changed data from model-generated messages.
    with store.db() as conn:
        schema(conn);conn.execute("INSERT OR REPLACE INTO ui_action_results VALUES(?,?,?)",(run_id,action["call_id"],store.encode(item)))

def report(run_id=None):
    with store.db() as conn:
        schema(conn)
        rows=conn.execute("""SELECT u.id,u.run_id,u.agent,u.stamp,u.input_tokens,u.output_tokens,u.latency_ms,u.status,
           a.catalog_id,a.provider,a.model,a.cost,a.reason,a.error FROM usage u LEFT JOIN ui_model_attempts a ON u.id=a.id
           WHERE """+("u.run_id=?" if run_id else "u.stamp>=?")+" ORDER BY u.rowid",(run_id or store.utc_day(),)).fetchall()
        actions=[json.loads(r["payload"]) for r in conn.execute("SELECT payload FROM ui_action_results WHERE run_id=? ORDER BY rowid",(run_id,))] if run_id else []
    attempts=[dict(r) for r in rows]
    with localcontext() as ctx:
        ctx.prec=50
        total=sum((Decimal(r["cost"]) for r in attempts if r["cost"] is not None),Decimal(0))
    unknown=sum(r["cost"] is None for r in attempts)
    return {"attempts":attempts,"actions":actions,"known_cost_usd":format(total,"f") if len(attempts)>unknown else None,"unknown_cost_calls":unknown,"calls":len(attempts),"input_tokens":sum(r["input_tokens"] or 0 for r in attempts),"output_tokens":sum(r["output_tokens"] or 0 for r in attempts),"unknown_token_calls":sum(r["input_tokens"] is None or r["output_tokens"] is None for r in attempts)}
