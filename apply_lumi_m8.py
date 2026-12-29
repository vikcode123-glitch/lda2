"""Install Lumi M8: safety, control and trust. Preview by default."""
import argparse
import shutil
from pathlib import Path
from datetime import datetime, timezone

FILES = {'app/api/ui_trust.py': 'from fastapi import APIRouter,Query\n'
                        'from pydantic import BaseModel,Field\n'
                        'from app.operations import ui_safety as s,ui_data as d,store,policy\n'
                        '\n'
                        'router=APIRouter(prefix="/api/ui/trust",tags=["Safety and privacy"])\n'
                        '\n'
                        'class SaveRules(BaseModel):\n'
                        '    rules:s.Rules\n'
                        '    etag:str=Field(min_length=64,max_length=64)\n'
                        '\n'
                        'class TestRule(BaseModel):\n'
                        '    rules:s.Rules\n'
                        '    actor:str=Field(min_length=1,max_length=100)\n'
                        '    tool:str=Field(min_length=1,max_length=100)\n'
                        '    args:dict=Field(default_factory=dict)\n'
                        '\n'
                        'class Reveal(BaseModel):\n'
                        '    thread_id:str=Field(max_length=100)\n'
                        '    token:str=Field(max_length=100)\n'
                        '    confirmation:str\n'
                        '\n'
                        'class ErasePlan(BaseModel):\n'
                        '    confirmation:str\n'
                        '    acknowledged:bool=False\n'
                        '\n'
                        '@router.get("/rules")\n'
                        'def rules():return s.read()\n'
                        '@router.put("/rules")\n'
                        'def save_rules(body:SaveRules):return s.save(body.rules,body.etag)\n'
                        '@router.post("/rules/test")\n'
                        'def test_rule(body:TestRule):return s.test_action(body.rules.model_dump(),body.actor,body.tool,body.args)\n'
                        '@router.get("/previews/{rid}")\n'
                        'def previews(rid:str):return s.previews(rid)\n'
                        '@router.get("/approvals")\n'
                        'def approvals():return {"server_time":store.now(),"items":policy.approvals()}\n'
                        '@router.get("/audit")\n'
                        'def audit(q:str=Query("",max_length=200),event:str=Query("",max_length=100),offset:int=Query(0,ge=0),limit:int=Query(500,ge=1,le=1000)):\n'
                        '    return s.audit(q,event,offset,limit)\n'
                        '@router.get("/audit/verify")\n'
                        'def verify():return store.verify_audit()\n'
                        '@router.get("/outbound")\n'
                        'def outbound():return s.outbound_list()\n'
                        '@router.get("/redactions")\n'
                        'def redactions():return s.redactions()\n'
                        '@router.post("/redactions/reveal")\n'
                        'def reveal(body:Reveal):return s.reveal(body.thread_id,body.token,body.confirmation)\n'
                        '@router.get("/data")\n'
                        'def data():return {"files":d.inventory()}\n'
                        '@router.get("/export")\n'
                        'def export():return d.export_data()\n'
                        '@router.post("/erase-plan")\n'
                        'def erase_plan(body:ErasePlan):return d.prepare(body.confirmation,body.acknowledged)\n',
 'app/operations/ui_data.py': '"""Export known local tables. Erasure is deliberately offline, with a one-use plan."""\n'
                              'import base64\n'
                              'import json\n'
                              'import os\n'
                              'import secrets\n'
                              'import sqlite3\n'
                              'import time\n'
                              'from contextlib import contextmanager\n'
                              'from pathlib import Path\n'
                              'from tempfile import NamedTemporaryFile\n'
                              'from fastapi import HTTPException\n'
                              'from app.core.config import config\n'
                              '\n'
                              'DBS=("assistant.db","operations.db","checkpoints.db","reminders.db","ui_knowledge.db","ui_uploads.db")\n'
                              'SUFFIXES=("","-wal","-shm","-journal")\n'
                              'EXPORT_TABLES={\n'
                              ' "assistant.db":{"tasks","events","notes","conversations","messages","workflows","memories","documents","change_history","ui_record_meta"},\n'
                              ' '
                              '"operations.db":{"runs","audit","approvals","usage","feedback","custom_agents","chat_threads","ui_artifacts","ui_meeting_tasks","ui_run_lineage","ui_run_preference","ui_memory_meta","ui_memory_origins","ui_action_previews","ui_outbound","ui_model_attempts","ui_action_results"},\n'
                              ' "reminders.db":None,"ui_knowledge.db":{"questions","evaluations","judgments"},"ui_uploads.db":{"uploads"}\n'
                              '}\n'
                              'MAX_EXPORT_BYTES=20*1024*1024\n'
                              '\n'
                              'def root():\n'
                              '    p=Path(config.settings.data_dir).resolve();p.mkdir(parents=True,exist_ok=True);return p\n'
                              '\n'
                              'def checked(name):\n'
                              '    p=root()/name\n'
                              '    if p.is_symlink() or p.resolve().parent!=root() or (p.exists() and not p.is_file()):\n'
                              '        raise HTTPException(409,"Unsafe database path; stop and inspect local data directory")\n'
                              '    return p\n'
                              '\n'
                              'def inventory():\n'
                              '    return [{"name":name+suffix,"bytes":p.stat().st_size} for name in DBS for suffix in SUFFIXES\n'
                              '            if (p:=checked(name+suffix)).exists()]\n'
                              '\n'
                              '@contextmanager\n'
                              'def server_guard():\n'
                              '    """OS-level exclusive lock, released after server exits or crashes."""\n'
                              '    p=checked(".lumi-db.lock")\n'
                              '    f=p.open("a+b")\n'
                              '    locked=False\n'
                              '    try:\n'
                              '        f.seek(0,2)\n'
                              '        if f.tell()==0:f.write(b"0");f.flush()\n'
                              '        f.seek(0)\n'
                              '        try:\n'
                              '            if os.name=="nt":\n'
                              '                import msvcrt\n'
                              '                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)\n'
                              '            else:\n'
                              '                import fcntl\n'
                              '                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)\n'
                              '            locked=True\n'
                              '        except OSError:raise RuntimeError("Another Lumi server or erase process is active. Stop it first.")\n'
                              '        yield\n'
                              '    finally:\n'
                              '        if locked:\n'
                              '            f.seek(0)\n'
                              '            if os.name=="nt":\n'
                              '                import msvcrt\n'
                              '                msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)\n'
                              '            else:\n'
                              '                import fcntl\n'
                              '                fcntl.flock(f.fileno(),fcntl.LOCK_UN)\n'
                              '        f.close()\n'
                              '\n'
                              'def export_data():\n'
                              '    # No raw checkpoint binaries, upload chunks, PII mapping table, config or keys.\n'
                              '    data={};size=0\n'
                              '    for name,allowed in EXPORT_TABLES.items():\n'
                              '        path=checked(name)\n'
                              '        if not path.exists():continue\n'
                              '        conn=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=3)\n'
                              '        conn.row_factory=sqlite3.Row\n'
                              '        try:\n'
                              '            conn.execute("BEGIN")\n'
                              '            tables=[r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type=\'table\' AND name NOT LIKE \'sqlite_%\'")]\n'
                              '            selected={}\n'
                              '            for table in tables:\n'
                              '                if allowed is not None and table not in allowed:continue\n'
                              '                safe=\'"\'+table.replace(\'"\',\'""\')+\'"\'\n'
                              '                rows=[]\n'
                              '                for r in conn.execute("SELECT * FROM "+safe):\n'
                              '                    item={k:(v if not isinstance(v,bytes) else {"base64":base64.b64encode(v).decode()}) for k,v in dict(r).items()}\n'
                              '                    size+=len(json.dumps(item,ensure_ascii=False).encode("utf-8"))\n'
                              '                    if size>MAX_EXPORT_BYTES:raise HTTPException(413,"Export exceeds 20 MiB; use an offline SQLite export")\n'
                              '                    rows.append(item)\n'
                              '                selected[table]=rows\n'
                              '            data[name]=selected\n'
                              '        finally:conn.close()\n'
                              '    return {"format":"lumi-local-records-v1","created":int(time.time()),"data":data,\n'
                              '            "excluded":["raw checkpoint binaries","cached knowledge text and document metadata","pii mapping table","upload chunks","configuration '
                              'and API credentials","workspace files"],"warning":"Export contains private records and may contain personal data or secrets entered in content."}\n'
                              '\n'
                              'def prepare(confirmation,acknowledged):\n'
                              '    if confirmation!="ERASE" or not acknowledged:raise HTTPException(422,"Type ERASE and confirm permanent database removal")\n'
                              '    names=[r["name"] for r in inventory()]\n'
                              '    token=secrets.token_urlsafe(24)\n'
                              '    plan={"token":token,"expires":int(time.time())+900,"names":names}\n'
                              '    path=checked(".lumi-erase-plan.json");temp=None\n'
                              '    try:\n'
                              '        with NamedTemporaryFile(mode="w",encoding="utf-8",dir=root(),delete=False) as f:\n'
                              '            json.dump(plan,f);temp=f.name\n'
                              '        os.replace(temp,path)\n'
                              '    finally:\n'
                              '        if temp and os.path.exists(temp):os.unlink(temp)\n'
                              '    return {"ticket":token,"expires":plan["expires"],"files":names}\n'
                              '\n'
                              'def erase(ticket,confirmation):\n'
                              '    if confirmation!="ERASE":raise ValueError("Exact ERASE confirmation required")\n'
                              '    with server_guard():\n'
                              '        path=checked(".lumi-erase-plan.json")\n'
                              '        if not path.is_file():raise ValueError("No erase plan; prepare it from the UI")\n'
                              '        plan=json.loads(path.read_text(encoding="utf-8"))\n'
                              '        if not secrets.compare_digest(str(plan.get("token","")),ticket) or plan.get("expires",0)<time.time():raise ValueError("Invalid or expired '
                              'erase ticket")\n'
                              '        allowed={n+s for n in DBS for s in SUFFIXES}\n'
                              '        if not set(plan.get("names",[]))<=allowed:raise ValueError("Invalid erase plan")\n'
                              '        # SQLite may create sidecars between preparation and shutdown; erase all known sidecars.\n'
                              '        paths=[checked(n+s) for n in DBS for s in SUFFIXES]\n'
                              '        path.unlink()  # Consume ticket before destructive work.\n'
                              '        deleted=[]\n'
                              '        for p in paths:\n'
                              '            if p.exists():\n'
                              '                try:p.unlink();deleted.append(p.name)\n'
                              '                except OSError as e:raise RuntimeError("Partial erase; removed: "+", ".join(deleted)+"; could not remove "+p.name) from e\n'
                              '        return deleted\n',
 'app/operations/ui_safety.py': '"""Single-user safety rules; actor overrides only tighten the global tool policy."""\n'
                                'import hashlib\n'
                                'import json\n'
                                'import os\n'
                                'import re\n'
                                'from pathlib import Path\n'
                                'from tempfile import NamedTemporaryFile\n'
                                'from threading import RLock\n'
                                'from typing import Literal\n'
                                'import yaml\n'
                                'from fastapi import HTTPException\n'
                                'from pydantic import BaseModel,ConfigDict,Field,model_validator\n'
                                'from app.operations import store\n'
                                '\n'
                                'LOCK=RLock()\n'
                                'RULES_PATH=Path("safety_rules.yaml")\n'
                                'READ={"list_reminders","list_tasks","get_task","list_events","list_notes","read_workspace_file","list_workspace_files","search_knowledge","recall_preferences","find_preference"}\n'
                                'WRITE={"create_reminder","create_calendar_reminder","schedule_daily_briefing","cancel_reminder","create_task","update_task","complete_task","create_event","create_note","remember_preference"}\n'
                                'FORBIDDEN={"delete_task","write_workspace_file","execute_command","send_email"}\n'
                                'TOOLS=READ|WRITE|FORBIDDEN\n'
                                'LEVEL={"allow":0,"approval":1,"blocked":2}\n'
                                '\n'
                                'class ActorRule(BaseModel):\n'
                                '    model_config=ConfigDict(extra="forbid")\n'
                                '    actor:str=Field(pattern=r"^[a-z][a-z0-9_-]{0,39}$")\n'
                                '    tool:str\n'
                                '    decision:Literal["allow","approval","blocked"]\n'
                                '\n'
                                'class Rules(BaseModel):\n'
                                '    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)\n'
                                '    allow:list[str]=Field(max_length=50)\n'
                                '    approval:list[str]=Field(max_length=50)\n'
                                '    blocked:list[str]=Field(max_length=50)\n'
                                '    actor_rules:list[ActorRule]=Field(default_factory=list,max_length=200)\n'
                                '    max_daily_model_calls:int=Field(ge=1,le=10000)\n'
                                '    max_run_model_calls:int=Field(ge=1,le=100)\n'
                                '    max_run_tool_calls:int=Field(ge=1,le=100)\n'
                                '    approval_timeout_seconds:int=Field(ge=10,le=86400)\n'
                                '    file_reads_alert_threshold:int=Field(ge=1,le=10000)\n'
                                '    input_usd_per_million:float|None=Field(default=None,ge=0,le=1000000)\n'
                                '    output_usd_per_million:float|None=Field(default=None,ge=0,le=1000000)\n'
                                '    daily_cost_alert_usd:float=Field(ge=0.01,le=1000000)\n'
                                '    daily_spend_limit_usd:float|None=Field(default=None,ge=0.01,le=1000000)\n'
                                '    @model_validator(mode="after")\n'
                                '    def safety(self):\n'
                                '        all_tools=self.allow+self.approval+self.blocked\n'
                                '        if len(all_tools)!=len(set(all_tools)):raise ValueError("Each tool may occur in only one global rule")\n'
                                '        if not set(self.allow)<=READ:raise ValueError("Only known read tools may be automatically allowed")\n'
                                '        if not set(self.approval)<=READ|WRITE:raise ValueError("Prohibited or unknown tools cannot be approved")\n'
                                '        if not set(self.blocked)<=TOOLS:raise ValueError("Unknown tool; unknown tools are blocked by default")\n'
                                '        if self.max_run_model_calls>self.max_daily_model_calls:raise ValueError("Run limit cannot exceed daily limit")\n'
                                '        seen=set()\n'
                                '        for r in self.actor_rules:\n'
                                '            if r.tool not in READ|WRITE:raise ValueError("Unknown or prohibited actor tool")\n'
                                '            pair=(r.actor,r.tool)\n'
                                '            if pair in seen:raise ValueError("Duplicate actor rule")\n'
                                '            seen.add(pair)\n'
                                '            if LEVEL[r.decision]<LEVEL[global_decision(self.model_dump(),r.tool)]:raise ValueError("Actor rule cannot weaken global policy")\n'
                                '        return self\n'
                                '\n'
                                'def global_decision(p,name):\n'
                                '    if name in FORBIDDEN or name not in TOOLS:return "blocked"\n'
                                '    if name in p.get("blocked",[]):return "blocked"\n'
                                '    if name in p.get("approval",[]):return "approval"\n'
                                '    if name in p.get("allow",[]) and name in READ:return "allow"\n'
                                '    return "blocked"\n'
                                '\n'
                                'def decision(p,name,actor=None):\n'
                                '    mode=global_decision(p,name)\n'
                                '    # Composite routing receives the strictest explicit override.\n'
                                '    for r in p.get("actor_rules",[]):\n'
                                '        if r["tool"]==name and r["actor"] in (actor or "").split("+") and LEVEL[r["decision"]]>LEVEL[mode]:\n'
                                '            mode=r["decision"]\n'
                                '    return mode\n'
                                '\n'
                                'def read():\n'
                                '    with LOCK:\n'
                                '        raw=RULES_PATH.read_bytes()\n'
                                '        data=Rules.model_validate(yaml.safe_load(raw)).model_dump()\n'
                                '        return {"rules":data,"etag":hashlib.sha256(raw).hexdigest(),"tools":sorted(TOOLS)}\n'
                                '\n'
                                'def save(new,etag):\n'
                                '    with LOCK:\n'
                                '        if read()["etag"]!=etag:raise HTTPException(409,"Rules changed elsewhere; reload")\n'
                                '        payload=yaml.safe_dump(new.model_dump(),sort_keys=False,allow_unicode=True)\n'
                                '        tmp=None\n'
                                '        try:\n'
                                '            with NamedTemporaryFile(mode="w",encoding="utf-8",dir=RULES_PATH.resolve().parent,delete=False) as f:\n'
                                '                f.write(payload);tmp=f.name\n'
                                '            os.replace(tmp,RULES_PATH)\n'
                                '        finally:\n'
                                '            if tmp and os.path.exists(tmp):os.unlink(tmp)\n'
                                '        store.record("rules.updated",detail={"actor":"local_user"})\n'
                                '        return read()\n'
                                '\n'
                                'def path_reason(name,args):\n'
                                '    if name not in {"read_workspace_file","list_workspace_files"}:return None\n'
                                '    from app.api import ui_files\n'
                                '    try:\n'
                                '        with ui_files.LOCK:ui_files.allowed(args.get("path",""),ui_files.read_rules())\n'
                                '    except (HTTPException,OSError,ValueError,TypeError):return "Outside current readable folder permissions"\n'
                                '    return None\n'
                                '\n'
                                'def test_action(rules,actor,tool,args):\n'
                                '    mode=decision(rules,tool,actor)\n'
                                '    if mode=="blocked":return {"decision":mode,"reason":"Blocked by global or actor rule; unknown tools are denied"}\n'
                                '    # Test assistant capability too, but do not invoke any tool.\n'
                                '    from app.operations import supervisor\n'
                                '    if actor!="workflow":\n'
                                '        agents=supervisor.agent_map()\n'
                                '        if not all(x in agents for x in actor.split("+")) or not any(tool in agents[x] for x in actor.split("+")):\n'
                                '            return {"decision":"blocked","reason":"Assistant does not have this tool"}\n'
                                '    reason=path_reason(tool,args)\n'
                                '    if reason:return {"decision":"blocked","reason":reason}\n'
                                '    return {"decision":mode,"reason":"Current folder and actor restrictions pass; actual arguments and execution are checked again"}\n'
                                '\n'
                                'def schema(c):\n'
                                '    c.execute("""CREATE TABLE IF NOT EXISTS ui_action_previews(\n'
                                '        run_id TEXT NOT NULL,call_id TEXT NOT NULL,actor TEXT NOT NULL,tool TEXT NOT NULL,\n'
                                '        state TEXT NOT NULL,decision TEXT NOT NULL,reason TEXT NOT NULL,args TEXT NOT NULL,\n'
                                '        dry INTEGER NOT NULL,stamp INTEGER NOT NULL,PRIMARY KEY(run_id,call_id))""")\n'
                                '    c.execute("""CREATE TABLE IF NOT EXISTS ui_outbound(\n'
                                '      id TEXT PRIMARY KEY,run_id TEXT NOT NULL,actor TEXT NOT NULL,provider TEXT,model TEXT,\n'
                                '      stamp INTEGER NOT NULL,metadata TEXT NOT NULL)""")\n'
                                '\n'
                                'def record_plan(rid,key,agent,name,args,action,dry,mode,reason):\n'
                                '    with store.db() as c:\n'
                                '        schema(c)\n'
                                '        c.execute("INSERT OR REPLACE INTO ui_action_previews VALUES(?,?,?,?,?,?,?,?,?,?)",\n'
                                '                  (rid,key,agent,name,action["status"],mode,reason,store.encode(args),int(dry),store.now()))\n'
                                '    store.record("policy."+action["status"],rid,{"actor":agent,"tool":name,"decision":mode,"rule":"global + actor + folder","reason":reason})\n'
                                '    if reason.startswith("Outside"):\n'
                                '        store.record("alert.denied_file_access",rid,{"actor":agent,"tool":name,"reason":reason})\n'
                                '\n'
                                'def previews(rid):\n'
                                '    with store.db() as c:\n'
                                '        schema(c)\n'
                                '        return [{**dict(r),"args":json.loads(r["args"]),"dry":bool(r["dry"])} for r in c.execute("SELECT * FROM ui_action_previews WHERE run_id=? '
                                'ORDER BY stamp,rowid",(rid,))]\n'
                                '\n'
                                'def dry_run(rid):\n'
                                '    try:return bool(store.get_run(rid)["detail"].get("dry_run"))\n'
                                '    except LookupError:return False\n'
                                '\n'
                                'def budget(c,rules,input_rate,output_rate):\n'
                                '    limit=rules.get("daily_spend_limit_usd")\n'
                                '    if limit is None:return\n'
                                '    if input_rate is None or output_rate is None:raise RuntimeError("Spending guard requires configured model rates")\n'
                                '    from decimal import Decimal\n'
                                '    rows=c.execute("SELECT estimated_usd FROM usage WHERE stamp>=?",(store.utc_day(),)).fetchall()\n'
                                '    if any(r[0] is None for r in rows):raise RuntimeError("Spending guard blocked: earlier costs are unknown or in progress")\n'
                                '    if sum((Decimal(str(r[0])) for r in rows),Decimal(0))>=Decimal(str(limit)):\n'
                                '        raise RuntimeError("Daily estimated spending limit reached")\n'
                                '\n'
                                'def outbound(cid,rid,actor,provider,model,messages):\n'
                                '    from app.operations.privacy import TOKEN\n'
                                '    metadata={"message_count":len(messages),"characters":0,"masked_occurrences":0,"unique_placeholders":0,"roles":{}}\n'
                                '    tokens=set()\n'
                                '    for msg in messages:\n'
                                '        value=store.encode(getattr(msg,"content",""))\n'
                                '        role=str(getattr(msg,"type","unknown"))\n'
                                '        metadata["roles"][role]=metadata["roles"].get(role,0)+1\n'
                                '        metadata["characters"]+=len(value)\n'
                                '        found=TOKEN.findall(value);metadata["masked_occurrences"]+=len(found);tokens.update(found)\n'
                                '    metadata["unique_placeholders"]=len(tokens)\n'
                                '    with store.db() as c:\n'
                                '        schema(c);c.execute("INSERT OR REPLACE INTO ui_outbound '
                                'VALUES(?,?,?,?,?,?,?)",(cid,rid,actor,provider,model,store.now(),store.encode(metadata)))\n'
                                '    store.record("privacy.outbound_attempt",rid,{"actor":actor,"call_id":cid,"masked_occurrences":metadata["masked_occurrences"]})\n'
                                '\n'
                                'def outbound_list():\n'
                                '    with store.db() as c:\n'
                                '        schema(c);return [{**dict(r),"metadata":json.loads(r["metadata"])} for r in c.execute("SELECT * FROM ui_outbound ORDER BY stamp '
                                'DESC,rowid DESC LIMIT 200")]\n'
                                '\n'
                                'def redactions():\n'
                                '    with store.db() as c:\n'
                                '        return [dict(r) for r in c.execute("SELECT thread_id,token FROM pii ORDER BY rowid DESC LIMIT 500")]\n'
                                '\n'
                                'def reveal(thread_id,token,confirmation):\n'
                                '    if confirmation!="REVEAL":raise HTTPException(422,"Type REVEAL exactly")\n'
                                '    with store.db() as c:\n'
                                '        r=c.execute("SELECT original FROM pii WHERE thread_id=? AND token=?",(thread_id,token)).fetchone()\n'
                                '    if not r:raise HTTPException(404,"Redaction not found")\n'
                                '    if re.match(r"(?i)(sk-ant-|AIza)",r[0]):raise HTTPException(403,"Credential-like values are not revealed by this screen")\n'
                                '    store.record("privacy.reveal",detail={"actor":"local_user","category":"redaction"})\n'
                                '    return {"original":r[0]}\n'
                                '\n'
                                'def audit(q="",event="",offset=0,limit=500):\n'
                                '    def escaped(s):return "%"+s.replace("\\\\","\\\\\\\\").replace("%","\\\\%").replace("_","\\\\_")+"%"\n'
                                '    params=[];clauses=[]\n'
                                '    if q:\n'
                                '        clauses.append("(event LIKE ? ESCAPE \'\\\\\' OR run_id LIKE ? ESCAPE \'\\\\\' OR detail LIKE ? ESCAPE \'\\\\\')")\n'
                                '        params.extend([escaped(q)]*3)\n'
                                '    if event:\n'
                                '        clauses.append("event LIKE ? ESCAPE \'\\\\\'");params.append(escaped(event))\n'
                                '    where=" WHERE "+" AND ".join(clauses) if clauses else ""\n'
                                '    with store.db() as c:\n'
                                '        total=c.execute("SELECT COUNT(*) FROM audit"+where,params).fetchone()[0]\n'
                                '        rows=c.execute("SELECT * FROM audit"+where+" ORDER BY seq DESC LIMIT ? OFFSET ?",(*params,limit,offset)).fetchall()\n'
                                '    entries=[]\n'
                                '    for row in rows:\n'
                                '        d=dict(row);d["id"]=str(d["seq"]);d["detail"]=json.loads(d["detail"]);entries.append(d)\n'
                                '    return {"items":entries,"total":total,"offset":offset}\n',
 'frontend/docs/M8-safety-trust.md': '# Milestone 8 — Safety, Control and Trust\n'
                                     '\n'
                                     '## Setup\n'
                                     '\n'
                                     'From project root after M7, stop backend and Vite:\n'
                                     '\n'
                                     '```powershell\n'
                                     'python apply_lumi_m8.py\n'
                                     'python apply_lumi_m8.py --apply\n'
                                     'python -m unittest discover -s tests -p "test_ui_trust.py" -v\n'
                                     'python -m unittest discover -s tests -p "test_ui_*.py" -v\n'
                                     'python -m uvicorn app.main:app --host 127.0.0.1 --port 8000\n'
                                     '```\n'
                                     '\n'
                                     'Second terminal: cd frontend; npm run build; npm run dev. No additional dependencies. Uses existing PyYAML and SQLite. The validated '
                                     'safety_rules.yaml reads original M10 rules and adds optional actor_rules and daily_spend_limit_usd. If customized rules contain unsupported '
                                     'names/fields, migration fails closed: review the YAML, do not remove security restrictions to make it work. Single local user, not '
                                     'multi-user RBAC.\n'
                                     '\n'
                                     '## Approval and dry run\n'
                                     '\n'
                                     'Chat: "Create a high priority task named TEST M8". Review proposal, Deny receives initial focus. Deny, then resume and check task not '
                                     'created. Repeat with approval, resume, verify one task. Test expiration by setting timeout to 10 seconds via Rules; existing requests keep '
                                     'the deadline assigned at creation. Wait before deciding or resuming. Expired pending or approved-but-unclaimed actions never execute. '
                                     'Current policy is rechecked before execution. Existing in-flight actions cannot be cancelled by a later rule change.\n'
                                     '\n'
                                     'Enable Dry run in Chat and request another task; inspect action previews and verify no task or approval created. The model still runs, so '
                                     'provider calls may cost money. Dry-run skips all tool invocations (including reads). Replay remains dry-run.\n'
                                     '\n'
                                     '## Rules\n'
                                     '\n'
                                     'Rules page: allow/ask/block, assistant-specific restrictions (only tighten global policy), model-call limits, approval expiry and '
                                     'file-access/spending alerts. Workspace folder configuration links to the existing Files page. Write operations cannot be configured as '
                                     'automatically allowed; permanently prohibited tools and unknown tools always block. Test a sample without executing. For injection scenario '
                                     'use actor email, tool send_email and args containing a sample recipient. Result Block. A malicious transcript/email may still influence '
                                     'model text; this is a policy boundary, not a general prompt-injection detector. Test read_workspace_file from knowledge assistant for denied '
                                     'path. Real blocked plans generate corresponding audit events. Never rely on model claims of completion.\n'
                                     '\n'
                                     'Daily spend limit is optional. When enabled, calls with missing price rates or unknown/in-progress earlier usage are blocked. Stop '
                                     'subsequent calls when estimated cumulative recorded cost reaches limit; this is not a provider-side cap or a guarantee against one-call '
                                     'overshoot. For the legacy gateway, configure a priced catalog model if using the M5 guard. Legacy direct workflow drafting uses legacy '
                                     'configured rates.\n'
                                     '\n'
                                     '## Audit, privacy, data\n'
                                     '\n'
                                     'Audit uses paginated search and the existing generalized windowed list. Verify checks hash links and contents. Does not detect a full '
                                     'malicious rewrite or tail truncation without an external trusted head. Outbound metadata records attempt counts/characters/placeholders, not '
                                     'raw prompts or proof of delivery. Existing masking handles matching email/phone/credential-like strings; not all personal details. Type '
                                     'REVEAL to view a mapped value locally; credential-like strings blocked. Original mappings and previous chat history remain in local SQLite. '
                                     'Alerts cover configured spending and file access thresholds, plus denied workspace file access via policy. Older runs may lack these '
                                     'events.\n'
                                     '\n'
                                     'Export downloads selected database-table JSON (20 MiB limit). Not a complete backup. Excludes raw conversation checkpoint binaries, cached '
                                     'knowledge text/doc metadata, upload chunks, raw redaction mappings, settings, credentials and workspace files. User-provided record content '
                                     'may include secrets. Keep exports private.\n'
                                     '\n'
                                     '## Erasure (only use on disposable data or after backup)\n'
                                     '\n'
                                     'In Privacy, type ERASE exactly and confirm. The app creates a short-lived ticket, without deleting data. Stop every backend process, worker, '
                                     'CLI script or other application that accesses Lumi databases. Run the exact generated command from root in the same virtual environment. The '
                                     'OS lock blocks erasure while a new M8 server is active. Old pre-M8 processes do not use the lock, so ensure they are stopped. CLI consumes '
                                     'ticket and removes only six named application SQLite databases and their sidecars. No arbitrary path deletion. This is irreversible '
                                     'application-data removal, not secure disk erasure. Workspace originals, config, API token, logs, exported copies, backups and provider '
                                     'copies are preserved; remove separately if needed. No automatic database restoration on partial failure. Run alembic upgrade head before '
                                     'restarting. Do not test this against valuable data.\n'
                                     '\n'
                                     '## Verification\n'
                                     '\n'
                                     'Tests include rules, immutable approval constraints, expired and denied actions, forged dry-run payload, recheck after approval, blocked '
                                     'email and outside-folder access, audit tamper detection, redaction reveal, spending guard and offline erase on temp files. Actual browser '
                                     'focus, live model provider calls and full Windows runtime require user testing.\n',
 'frontend/src/features/trust/ApprovalsPage.tsx': "import {useEffect,useRef,useState} from 'react';\n"
                                                  "import {Link} from 'react-router-dom';\n"
                                                  "import {useTrustApprovalsQuery,useDecideTrustMutation,useActionPreviewsQuery} from './trustApi';\n"
                                                  "import type {ApprovalInfo} from './trustApi';\n"
                                                  "import {err} from '../operations/operationsApi';\n"
                                                  "import s from './Trust.module.scss';\n"
                                                  'export function Failure({error}:{error:unknown}){return error?<p role="alert" className={s.error}>{err(error)}</p>:null}\n'
                                                  'function useClock(){const [time,setTime]=useState(()=>Date.now()/1000);useEffect(()=>{const '
                                                  't=setInterval(()=>setTime(Date.now()/1000),1000);return()=>clearInterval(t)},[]);return time}\n'
                                                  'export function ApprovalDialog({item,now,onClose}:{item:ApprovalInfo;now:number;onClose:()=>void}){\n'
                                                  ' const dialog=useRef<HTMLDialogElement>(null);const deny=useRef<HTMLButtonElement>(null);const '
                                                  '[decide,state]=useDecideTrustMutation();\n'
                                                  " const pending=item.status==='pending'&&item.deadline>now;\n"
                                                  ' useEffect(()=>{const el=dialog.current;el?.showModal();deny.current?.focus();return()=>{if(el?.open)el.close()}},[]);\n'
                                                  ' async function submit(approve:boolean){try{await decide({id:item.id,approve}).unwrap();onClose()}catch{/* error visible */}}\n'
                                                  ' return <dialog ref={dialog} className={s.dialog} aria-labelledby="approval-title" '
                                                  'onCancel={e=>{e.preventDefault();onClose()}}><h2 id="approval-title">Review assistant '
                                                  'action</h2><p><strong>{item.tool}</strong> · {item.agent}</p><p>Requester: {item.agent} · Rule: ask first</p><p>Risk: changes '
                                                  'or access may occur if approved. Verify the exact fields before '
                                                  'continuing.</p><pre>{JSON.stringify(item.args,null,2)}</pre><p>Expiry: {new Date(item.deadline*1000).toLocaleString()} · '
                                                  "{pending?Math.ceil(item.deadline-now)+' seconds remaining':item.status==='pending'?'Expired':item.status}</p><p>Preview only — "
                                                  'reviewing does not execute the action.</p><Failure error={state.error}/><div className={s.row}><button ref={deny} autoFocus '
                                                  'disabled={!pending||state.isLoading} onClick={()=>void submit(false)}>Deny</button><button className="primary" '
                                                  'disabled={!pending||state.isLoading} onClick={()=>void submit(true)}>Approve</button><button '
                                                  'onClick={onClose}>Close</button></div></dialog>\n'
                                                  '}\n'
                                                  'export function ApprovalsPage(){\n'
                                                  ' const clock=useClock(),q=useTrustApprovalsQuery(undefined,{pollingInterval:2000});const '
                                                  "[selected,setSelected]=useState(''),[filter,setFilter]=useState('pending');\n"
                                                  ' // Server timestamp is authoritative; client ticks are approximate between refreshes.\n'
                                                  ' const now=q.data? q.data.server_time+Math.max(0,Math.min(5,clock-(q.fulfilledTimeStamp??Date.now())/1000)):clock;\n'
                                                  ' const items=q.error?[]:q.currentData?.items??[];\n'
                                                  ' const chosen=items.find(x=>x.id===selected);\n'
                                                  " const status=(a:ApprovalInfo)=>a.status==='pending'&&a.deadline<=now?'expired':a.status;\n"
                                                  ' return <div className={s.page}><h1>Approvals</h1><section className="card"><label>Status<select value={filter} '
                                                  "onChange={e=>setFilter(e.target.value)}>{['pending','approved','rejected','expired','completed','failed','cancelled','all'].map(x=><option "
                                                  'key={x} value={x}>{x}</option>)}</select></label><Failure '
                                                  "error={q.error}/>{items.filter(a=>filter==='all'||status(a)===filter).map(a=><article key={a.id} className={s.panel}><div "
                                                  'className={s.row}><strong>{a.tool}</strong><span '
                                                  "className={status(a)==='expired'?s.error:undefined}>{status(a)}</span></div><small>{a.agent} · deadline {new "
                                                  'Date(a.deadline*1000).toLocaleString()}</small><pre>{JSON.stringify(a.args,null,2)}</pre><div className={s.row}><button '
                                                  "onClick={()=>setSelected(a.id)}>{status(a)==='pending'?'Review action':'Inspect'}</button><Link "
                                                  "to={'/runs/'+a.run_id}>Run</Link></div></article>)}{!items.some(a=>filter==='all'||status(a)===filter)&&!q.error&&<p>No "
                                                  'matching approvals.</p>}</section>{chosen&&<ApprovalDialog key={chosen.id} item={chosen} now={now} '
                                                  "onClose={()=>{setSelected('');void q.refetch()}}/>}</div>\n"
                                                  '}\n'
                                                  'export function ActionPreviews({id}:{id:string}){\n'
                                                  ' const q=useActionPreviewsQuery(id,{pollingInterval:2000,skip:!id});\n'
                                                  ' return <details className="card"><summary>Policy decisions and action previews</summary><Failure '
                                                  'error={q.error}/>{!q.error&&q.currentData?.map(p=><article key={p.call_id} className={s.panel}><strong>{p.tool} · '
                                                  "{p.state}</strong><p>{p.reason} · {p.decision}{p.dry?' · dry run (no "
                                                  "execution)':''}</p><pre>{JSON.stringify(p.args,null,2)}</pre></article>)}{!q.currentData?.length&&!q.error&&<p>No action plan "
                                                  'recorded.</p>}</details>\n'
                                                  '}\n',
 'frontend/src/features/trust/AuditPage.tsx': "import {useState} from 'react';\n"
                                              "import {Link} from 'react-router-dom';\n"
                                              "import {WindowedList} from '../records/WindowedList';\n"
                                              "import {useAuditLogQuery,useVerifyAuditMutation} from './trustApi';\n"
                                              "import type {AuditItem} from './trustApi';\n"
                                              "import {Failure} from './ApprovalsPage';\n"
                                              "import s from './Trust.module.scss';\n"
                                              'export function AuditPage(){\n'
                                              ' const '
                                              "[q,setQ]=useState(''),[event,setEvent]=useState(''),[offset,setOffset]=useState(0),[selected,setSelected]=useState<AuditItem|null>(null);\n"
                                              ' const log=useAuditLogQuery({q,event,offset});const [verify,result]=useVerifyAuditMutation();\n'
                                              ' const rows=log.error?[]:log.currentData?.items??[];\n'
                                              ' return <div className={s.page}><h1>Audit log</h1><section className="card"><div className={s.row}><button onClick={()=>void '
                                              'verify()} disabled={result.isLoading}>Verify integrity</button><button onClick={()=>void '
                                              'log.refetch()}>Refresh</button></div><Failure error={result.error}/>{result.data&&<p '
                                              'className={result.data.valid?s.success:s.error} role="status">{result.data.valid?\'Hash chain valid · \'+result.data.entries+\' '
                                              "entries':'Modification detected at entry '+result.data.sequence}</p>}<small>Verification detects inconsistent hashes and links, not "
                                              'a complete malicious rewrite or tail truncation. Local audit is tamper-evident, not immutable.</small><label>Search<input value={q} '
                                              'onChange={e=>{setQ(e.target.value);setOffset(0);setSelected(null)}}/></label><label>Event filter<select value={event} '
                                              "onChange={e=>{setEvent(e.target.value);setOffset(0);setSelected(null)}}>{['','policy.','approval.','tool.','model.','alert.','privacy.','rules.','run.','node.'].map(x=><option "
                                              "key={x} value={x}>{x||'All events'}</option>)}</select></label><Failure error={log.error}/><WindowedList items={rows} "
                                              'resetKey={q+event+offset} render={a=><button className={s.auditRow} '
                                              'onClick={()=>setSelected(a)}><strong>{a.event}</strong><small>{new Date(a.stamp*1000).toLocaleString()} · '
                                              "{String(a.detail.actor??a.detail.agent??'system / historical')} · {String(a.detail.decision??'—')}</small></button>}/><div "
                                              'className={s.row}><button disabled={!offset} '
                                              'onClick={()=>setOffset(v=>Math.max(0,v-500))}>Previous</button><small>{rows.length?offset+1:0}–{offset+rows.length} of '
                                              '{log.currentData?.total??0}</small><button disabled={offset+500>=(log.currentData?.total??0)} '
                                              'onClick={()=>setOffset(v=>v+500)}>Next</button></div></section>{selected&&<section className="card"><h2>Entry '
                                              '{selected.seq}</h2><p>{selected.event} · {new Date(selected.stamp*1000).toLocaleString()}</p><p>Rule: '
                                              "{String(selected.detail.rule??'Not recorded for historical "
                                              "event')}</p><pre>{JSON.stringify(selected.detail,null,2)}</pre>{selected.run_id&&<Link to={'/runs/'+selected.run_id}>Open "
                                              'run</Link>}<small>Digest: {selected.digest}</small></section>}</div>\n'
                                              '}\n',
 'frontend/src/features/trust/PrivacyPage.tsx': "import {useState} from 'react';\n"
                                                "import {Link} from 'react-router-dom';\n"
                                                'import '
                                                '{useOutboundQuery,useRedactionsQuery,useRevealRedactionMutation,useAlertsQuery,useDataInventoryQuery,useExportDataMutation,useErasePlanMutation} '
                                                "from './trustApi';\n"
                                                "import type {Redaction} from './trustApi';\n"
                                                "import {Failure} from './ApprovalsPage';\n"
                                                "import s from './Trust.module.scss';\n"
                                                'function RedactionView({item,onClose}:{item:Redaction;onClose:()=>void}){\n'
                                                " const [confirm,setConfirm]=useState(''),[reveal,state]=useRevealRedactionMutation();\n"
                                                ' return <div className={s.panel}><p>Revealing is local, and recorded in audit. Do not share the result.</p><label>Type '
                                                'REVEAL<input value={confirm} onChange={e=>setConfirm(e.target.value)} autoComplete="off"/></label><div className={s.row}><button '
                                                "disabled={confirm!=='REVEAL'||state.isLoading} onClick={()=>void reveal({...item,confirmation:confirm})}>Reveal "
                                                'locally</button><button onClick={()=>{state.reset();onClose()}}>Hide</button></div><Failure error={state.error}/>{state.data&&<p '
                                                'className={s.text}>{state.data.original}</p>}</div>\n'
                                                '}\n'
                                                'export function PrivacyPage(){\n'
                                                ' const '
                                                'out=useOutboundQuery(undefined,{pollingInterval:10000}),red=useRedactionsQuery(),alerts=useAlertsQuery(undefined,{pollingInterval:5000});\n'
                                                ' const data=useDataInventoryQuery(),[exp,es]=useExportDataMutation(),[plan,ps]=useErasePlanMutation();\n'
                                                ' const '
                                                "[selected,setSelected]=useState<Redaction|null>(null),[confirmation,setConfirmation]=useState(''),[ack,setAck]=useState(false);\n"
                                                ' async function download(){try{const json=await exp().unwrap();const blob=new '
                                                "Blob([JSON.stringify(json,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const "
                                                "a=document.createElement('a');a.href=url;a.download='lumi-records.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);es.reset()}catch{/* "
                                                'error visible */}}\n'
                                                ' return <div className={s.page}><h1>Privacy and control</h1><section className="card"><h2>Provider transfer '
                                                'attempts</h2><p>Counts describe message content submitted to the configured model, not proof of delivery. Masking is best-effort; '
                                                'names and other sensitive text may remain.</p><Failure error={out.error}/>{!out.error&&out.currentData?.map(x=><article '
                                                "key={x.id} className={s.panel}><strong>{x.provider??'Existing gateway'} · {x.model??'Configured model'}</strong><small>{new "
                                                'Date(x.stamp*1000).toLocaleString()} · {x.actor}</small><p>{x.metadata.message_count} messages · {x.metadata.characters} '
                                                'characters · {x.metadata.masked_occurrences} masked occurrences · {x.metadata.unique_placeholders} unique labels</p><Link '
                                                "to={'/runs/'+x.run_id}>Run</Link></article>)}{!out.currentData?.length&&!out.error&&<p>No instrumented provider "
                                                'attempts.</p>}</section>\n'
                                                ' <section className="card"><h2>Masked values</h2><p>Consistent placeholders are reused within their original scope. Original '
                                                'values are not displayed unless you explicitly reveal them.</p><Failure '
                                                'error={red.error}/>{!red.error&&red.currentData?.map(x=><div key={x.thread_id+x.token} '
                                                'className={s.row}><code>{x.token}</code><button onClick={()=>setSelected(x)}>Inspect</button></div>)}{selected&&<RedactionView '
                                                'key={selected.thread_id+selected.token} item={selected} onClose={()=>setSelected(null)}/>}</section>\n'
                                                ' <section className="card"><h2>Safety alerts</h2><Failure '
                                                'error={alerts.error}/>{!alerts.error&&alerts.currentData?.map(x=><article key={x.id} '
                                                'className={s.panel}><strong>{x.event}</strong><small>{new '
                                                'Date(x.stamp*1000).toLocaleString()}</small><pre>{JSON.stringify(x.detail,null,2)}</pre>{x.run_id&&<Link '
                                                "to={'/runs/'+x.run_id}>Run</Link>}</article>)}{!alerts.currentData?.length&&!alerts.error&&<p>No recorded alerts.</p>}</section>\n"
                                                ' <section className="card"><h2>Export local records</h2><p>Download a private JSON export of selected database tables. Raw '
                                                'checkpoints, redaction mappings, credentials, cached knowledge text, upload chunks and workspace files are excluded. The export '
                                                'itself may contain personal data.</p><button disabled={es.isLoading} onClick={()=>void download()}>Download JSON</button><Failure '
                                                'error={es.error}/></section>\n'
                                                ' <section className="card"><h2>Erase local databases</h2><p className={s.error}>Permanent removal of the known application '
                                                'databases, including tasks, conversations, reminders and index. This cannot be undone through Lumi. Workspace files, '
                                                'configuration, tokens, logs, exports, backups and provider copies are not erased.</p><Failure '
                                                'error={data.error}/>{data.data?.files.map(x=><small key={x.name}>{x.name} · {Math.ceil(x.bytes/1024)} KB</small>)}<label>Type '
                                                'ERASE exactly<input value={confirmation} onChange={e=>setConfirmation(e.target.value)}/></label><label className={s.check}><input '
                                                'type="checkbox" checked={ack} onChange={e=>setAck(e.target.checked)}/> I understand this removes application records. I will stop '
                                                "all backend processes first.</label><button disabled={confirmation!=='ERASE'||!ack||ps.isLoading} onClick={()=>void "
                                                'plan({confirmation,acknowledged:ack})}>Prepare offline erase</button><Failure error={ps.error}/>{ps.data&&<div '
                                                'className={s.panel}><strong>Erase plan prepared; no data has been deleted.</strong><p>Stop all backend processes. Before {new '
                                                'Date(ps.data.expires*1000).toLocaleTimeString()}, run this from the project root:</p><pre>python -m scripts.erase_local_data '
                                                '--ticket {ps.data.ticket} --confirm ERASE</pre><p>Then run alembic upgrade head before restarting the backend. Erasure is not '
                                                'secure disk wiping.</p></div>}</section></div>\n'
                                                '}\n',
 'frontend/src/features/trust/RulesPage.tsx': "import {useState} from 'react';\n"
                                              "import {Link} from 'react-router-dom';\n"
                                              "import {useTrustRulesQuery,useSaveTrustRulesMutation,useTestRuleMutation} from './trustApi';\n"
                                              "import type {RuleDoc,Rules,Decision,ActorRule} from './trustApi';\n"
                                              "import {Failure} from './ApprovalsPage';\n"
                                              "import s from './Trust.module.scss';\n"
                                              "const labels:Record<Decision,string>={allow:'Allow',approval:'Ask first',blocked:'Block'};\n"
                                              'function Editor({doc}:{doc:RuleDoc}){\n'
                                              ' const '
                                              "[rules,setRules]=useState<Rules>(doc.rules),[actor,setActor]=useState('tasks'),[tool,setTool]=useState('create_task'),[args,setArgs]=useState('{}'),[error,setError]=useState('');\n"
                                              ' const [save,ss]=useSaveTrustRulesMutation(),[test,ts]=useTestRuleMutation();\n'
                                              " function mode(name:string):Decision{return rules.allow.includes(name)?'allow':rules.approval.includes(name)?'approval':'blocked'}\n"
                                              ' function '
                                              'change(name:string,value:Decision){setRules(r=>({...r,allow:r.allow.filter(n=>n!==name),approval:r.approval.filter(n=>n!==name),blocked:r.blocked.filter(n=>n!==name),[value]:[...r[value].filter(n=>n!==name),name]}))}\n'
                                              " function number(key:keyof Rules,value:string){setRules(r=>({...r,[key]:value===''?null:Number(value)}))}\n"
                                              ' function actorEdit(i:number,key:keyof '
                                              'ActorRule,value:string){setRules(r=>({...r,actor_rules:r.actor_rules.map((x,j)=>i===j?{...x,[key]:value}:x)}))}\n'
                                              " async function verify(){try{const parsed=JSON.parse(args);if(!parsed||typeof parsed!=='object'||Array.isArray(parsed))throw new "
                                              "Error('Use a JSON object');setError('');await test({rules,actor,tool,args:parsed}).unwrap()}catch(e){if(e instanceof "
                                              'Error)setError(e.message)}}\n'
                                              ' return <div className={s.page}><section className="card"><h2>Global tool decisions</h2><p>Writes always require approval or are '
                                              'blocked. Unknown tools are blocked.</p>{doc.tools.map(n=><label key={n} className={s.rule}>{n}<select value={mode(n)} '
                                              "onChange={e=>change(n,e.target.value as Decision)}>{(['allow','approval','blocked'] as const).map(d=><option key={d} "
                                              'value={d}>{labels[d]}</option>)}</select></label>)}</section>\n'
                                              ' <section className="card"><h2>Assistant-specific restrictions</h2><p>Overrides can only tighten the global '
                                              'policy.</p>{rules.actor_rules.map((r,i)=><div key={i} className={s.panel}><label>Actor<input value={r.actor} '
                                              "onChange={e=>actorEdit(i,'actor',e.target.value)}/></label><label>Tool<select value={r.tool} "
                                              "onChange={e=>actorEdit(i,'tool',e.target.value)}>{doc.tools.map(n=><option "
                                              'key={n}>{n}</option>)}</select></label><label>Decision<select value={r.decision} '
                                              "onChange={e=>actorEdit(i,'decision',e.target.value)}>{(['allow','approval','blocked'] as const).map(d=><option key={d} "
                                              'value={d}>{labels[d]}</option>)}</select></label><button '
                                              'onClick={()=>setRules(v=>({...v,actor_rules:v.actor_rules.filter((_,j)=>j!==i)}))}>Remove rule</button></div>)}<button '
                                              "onClick={()=>setRules(r=>({...r,actor_rules:[...r.actor_rules,{actor:'tasks',tool:'create_task',decision:'blocked'}]}))}>Add "
                                              'restriction</button></section>\n'
                                              ' <section className="card"><h2>Limits and spending</h2>{([[\'max_daily_model_calls\',\'Daily model '
                                              "calls'],['max_run_model_calls','Model calls per run'],['max_run_tool_calls','Tool calls per "
                                              "run'],['approval_timeout_seconds','Approval timeout (seconds)'],['file_reads_alert_threshold','Daily file access "
                                              "alert'],['daily_cost_alert_usd','Daily spending alert USD'],['daily_spend_limit_usd','Estimated daily spending stop USD (blank = "
                                              "disabled)'],['input_usd_per_million','Legacy input USD per million (optional)'],['output_usd_per_million','Legacy output USD per "
                                              'million (optional)\']] as const).map(([k,label])=><label key={k}>{label}<input type="number" min="0" step="any" '
                                              "value={rules[k]??''} onChange={e=>number(k,e.target.value)}/></label>)}<p>Estimated cap stops subsequent calls; unknown rates or "
                                              'prior costs block new calls while enabled. It cannot guarantee provider billing or prevent a single call exceeding the '
                                              'cap.</p><Link to="/files">Configure readable and writable workspace folders</Link></section>\n'
                                              ' <section className="card"><h2>Test sample action</h2><label>Assistant<input value={actor} '
                                              'onChange={e=>setActor(e.target.value)}/></label><label>Tool<input value={tool} '
                                              'onChange={e=>setTool(e.target.value)}/></label><label>Arguments JSON<textarea value={args} '
                                              'onChange={e=>setArgs(e.target.value)}/></label><button disabled={ts.isLoading} onClick={()=>void verify()}>Test without '
                                              'executing</button>{error&&<p role="alert">{error}</p>}<Failure error={ts.error}/>{ts.data&&<p '
                                              'role="status">{labels[ts.data.decision]} · {ts.data.reason}</p>}</section>\n'
                                              ' <Failure error={ss.error}/>{ss.error&&<pre>{JSON.stringify((ss.error as {data?:unknown}).data,null,2)}</pre>}<button '
                                              'className="primary" disabled={ss.isLoading} onClick={()=>void save({rules,etag:doc.etag})}>Validate and save rules</button></div>\n'
                                              '}\n'
                                              'export function RulesPage(){const q=useTrustRulesQuery();return <div className={s.page}><h1>Safety rules</h1><Failure '
                                              'error={q.error}/>{q.data&&!q.error&&<Editor key={q.data.etag} doc={q.data}/>}</div>}\n',
 'frontend/src/features/trust/Trust.module.scss': '.page{display:grid;gap:var(--space-4);min-width:0}.page section,.page form{display:grid;gap:var(--space-3)}.page '
                                                  'label{display:grid;gap:var(--space-1)}.page .check{display:flex;gap:var(--space-2);align-items:start}.check '
                                                  'input{width:auto;min-height:0}.row{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:var(--space-3)}.row>div{min-width:0}.page '
                                                  'small,.dialog small{display:block;color:var(--text-2);overflow-wrap:anywhere}.page pre,.dialog '
                                                  'pre,.text{white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%}.panel{border:1px solid '
                                                  'var(--border);padding:var(--space-3);border-radius:var(--radius-lg);background:var(--bg-base);display:grid;gap:var(--space-2);min-width:0}.error{background:var(--error-soft);color:var(--error-text);padding:var(--space-2);border-radius:var(--radius-md)}.success{background:var(--success-soft);color:var(--success-text);padding:var(--space-2);border-radius:var(--radius-md)}.page '
                                                  '.rule{display:grid;grid-template-columns:minmax(0,1fr) '
                                                  'minmax(106px,160px);align-items:center;gap:var(--space-2);overflow-wrap:anywhere}.dialog{max-width:min(620px,90vw);max-height:85vh;overflow:auto;box-sizing:border-box;background:var(--bg-surface);color:var(--text);border:1px '
                                                  'solid '
                                                  'var(--border);border-radius:var(--radius-xl);padding:var(--space-6)}.dialog::backdrop{background:rgba(0,0,0,.45)}.dialog>*+*{margin-top:var(--space-3)}.auditRow{display:grid;text-align:left;gap:var(--space-1);width:100%;max-height:80px;overflow:hidden;white-space:normal}\n',
 'frontend/src/features/trust/trustApi.ts': "import {api} from '../../api/api';\n"
                                            "import type {Approval} from '../operations/operationsApi';\n"
                                            "export type Decision='allow'|'approval'|'blocked';\n"
                                            'export interface ActorRule{actor:string;tool:string;decision:Decision}\n'
                                            'export interface Rules '
                                            '{allow:string[];approval:string[];blocked:string[];actor_rules:ActorRule[];max_daily_model_calls:number;max_run_model_calls:number;max_run_tool_calls:number;approval_timeout_seconds:number;file_reads_alert_threshold:number;input_usd_per_million:number|null;output_usd_per_million:number|null;daily_cost_alert_usd:number;daily_spend_limit_usd:number|null}\n'
                                            'export interface RuleDoc{rules:Rules;etag:string;tools:string[]}\n'
                                            'export interface ApprovalInfo extends Approval{agent:string;run_id:string;deadline:number;result:unknown}\n'
                                            'export interface '
                                            'Preview{run_id:string;call_id:string;actor:string;tool:string;state:string;decision:Decision;reason:string;args:Record<string,unknown>;dry:boolean;stamp:number}\n'
                                            'export interface '
                                            'AuditItem{id:string;seq:number;stamp:number;event:string;run_id:string;detail:Record<string,unknown>;digest:string;previous:string}\n'
                                            'export interface '
                                            'Outbound{id:string;run_id:string;actor:string;provider:string|null;model:string|null;stamp:number;metadata:{message_count:number;characters:number;masked_occurrences:number;unique_placeholders:number;roles:Record<string,number>}}\n'
                                            'export interface Redaction{thread_id:string;token:string}\n'
                                            "const u='/api/ui/trust';\n"
                                            'const '
                                            "ext=api.enhanceEndpoints({addTagTypes:['TrustRules','TrustApprovals','TrustAudit','Privacy']}).injectEndpoints({endpoints:b=>({\n"
                                            " trustRules:b.query<RuleDoc,void>({query:()=>u+'/rules',providesTags:['TrustRules']}),\n"
                                            ' '
                                            "saveTrustRules:b.mutation<RuleDoc,{rules:Rules;etag:string}>({query:body=>({url:u+'/rules',method:'PUT',body}),invalidatesTags:['TrustRules','TrustAudit']}),\n"
                                            ' '
                                            "testRule:b.mutation<{decision:Decision;reason:string},{rules:Rules;actor:string;tool:string;args:Record<string,unknown>}>({query:body=>({url:u+'/rules/test',method:'POST',body})}),\n"
                                            " trustApprovals:b.query<{server_time:number;items:ApprovalInfo[]},void>({query:()=>u+'/approvals',providesTags:['TrustApprovals']}),\n"
                                            ' '
                                            "decideTrust:b.mutation<{status:string},{id:string;approve:boolean}>({query:({id,approve})=>({url:'/api/approvals/'+encodeURIComponent(id)+'/decision',method:'POST',body:{approve}}),invalidatesTags:['TrustApprovals','TrustAudit','Overview']}),\n"
                                            " actionPreviews:b.query<Preview[],string>({query:id=>u+'/previews/'+encodeURIComponent(id)}),\n"
                                            ' '
                                            "auditLog:b.query<{items:AuditItem[];total:number;offset:number},{q:string;event:string;offset:number}>({query:params=>({url:u+'/audit',params:{...params,limit:500}}),providesTags:['TrustAudit']}),\n"
                                            ' '
                                            "verifyAudit:b.mutation<{valid:boolean;entries?:number;sequence?:number;head?:string},void>({query:()=>({url:u+'/audit/verify',method:'GET',timeout:60000})}),\n"
                                            " outbound:b.query<Outbound[],void>({query:()=>u+'/outbound',providesTags:['Privacy']}),\n"
                                            " redactions:b.query<Redaction[],void>({query:()=>u+'/redactions',providesTags:['Privacy']}),\n"
                                            ' '
                                            "revealRedaction:b.mutation<{original:string},{thread_id:string;token:string;confirmation:string}>({query:body=>({url:u+'/redactions/reveal',method:'POST',body})}),\n"
                                            ' '
                                            "alerts:b.query<AuditItem[],void>({query:()=>({url:u+'/audit',params:{event:'alert.',limit:100}}),transformResponse:(r:{items:AuditItem[]})=>r.items}),\n"
                                            " dataInventory:b.query<{files:{name:string;bytes:number}[]},void>({query:()=>u+'/data'}),\n"
                                            " exportData:b.mutation<Record<string,unknown>,void>({query:()=>({url:u+'/export',method:'GET',timeout:60000})}),\n"
                                            ' '
                                            "erasePlan:b.mutation<{ticket:string;expires:number;files:string[]},{confirmation:string;acknowledged:boolean}>({query:body=>({url:u+'/erase-plan',method:'POST',body})}),\n"
                                            '})});\n'
                                            'export const '
                                            '{useTrustRulesQuery,useSaveTrustRulesMutation,useTestRuleMutation,useTrustApprovalsQuery,useDecideTrustMutation,useActionPreviewsQuery,useAuditLogQuery,useVerifyAuditMutation,useOutboundQuery,useRedactionsQuery,useRevealRedactionMutation,useAlertsQuery,useDataInventoryQuery,useExportDataMutation,useErasePlanMutation}=ext;\n',
 'scripts/erase_local_data.py': '"""Offline erase tool: requires a UI-issued ticket, exact confirmation, and server shutdown."""\n'
                                'import argparse\n'
                                'from app.operations.ui_data import erase\n'
                                '\n'
                                'def main():\n'
                                '    p=argparse.ArgumentParser(description=__doc__)\n'
                                '    p.add_argument("--ticket",required=True)\n'
                                '    p.add_argument("--confirm",required=True)\n'
                                '    args=p.parse_args()\n'
                                '    try:\n'
                                '        print("Removed:",", ".join(erase(args.ticket,args.confirm)) or "No database files")\n'
                                '        print("Reinitialize assistant.db with your existing Alembic migration before starting Lumi.")\n'
                                '    except Exception as exc:\n'
                                '        p.exit(1,"Erase stopped: "+str(exc)+"\\n")\n'
                                'if __name__=="__main__":main()\n',
 'tests/test_ui_trust.py': 'import json\n'
                           'import sqlite3\n'
                           'import tempfile\n'
                           'import unittest\n'
                           'from pathlib import Path\n'
                           'from types import SimpleNamespace\n'
                           'from unittest.mock import patch\n'
                           'from fastapi import HTTPException\n'
                           'from pydantic import BaseModel,ValidationError\n'
                           'from app.operations import ui_safety as s,ui_data as d,store,policy,privacy\n'
                           'from app.api import ui_files\n'
                           '\n'
                           'class Args(BaseModel):\n'
                           '    title:str\n'
                           '\n'
                           'class Tool:\n'
                           '    name="create_task"\n'
                           '    def __init__(self):self.count=0\n'
                           '    def get_input_schema(self):return Args\n'
                           '    def invoke(self,args):\n'
                           '        self.count+=1\n'
                           '        return {"id":"demo"}\n'
                           '\n'
                           'class Tests(unittest.TestCase):\n'
                           '    def setUp(self):\n'
                           '        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name).resolve()\n'
                           '        cfg=SimpleNamespace(settings=SimpleNamespace(data_dir=self.root))\n'
                           '        self.rules=self.root/"safety_rules.yaml"\n'
                           '        self.rules.write_text(Path("safety_rules.yaml").read_text())\n'
                           '        self.folder=self.root/"workspace";self.folder.mkdir()\n'
                           '        self.permissions=self.root/"workspace_permissions.json"\n'
                           '        self.permissions.write_text(json.dumps({str(self.folder):["read"]}))\n'
                           '        self.tool=Tool()\n'
                           '        for mod,attr,value in '
                           '[(store,"config",cfg),(d,"config",cfg),(s,"RULES_PATH",self.rules),(ui_files,"PERMISSIONS_FILE",self.permissions),(policy,"get_tools",lambda:{"create_task":self.tool})]:\n'
                           '            p=patch.object(mod,attr,value);p.start();self.addCleanup(p.stop)\n'
                           '    def plan(self,rid,key="x",dry=False):\n'
                           '        return policy.plan_action(rid,key,"tasks","create_task",{"title":"Study"},{"create_task"},dry)\n'
                           '    def test_rules_validation_and_conflict(self):\n'
                           '        doc=s.read();data=doc["rules"]\n'
                           '        self.assertEqual(s.decision(data,"send_email"),"blocked")\n'
                           '        data["allow"].append("create_task");data["approval"].remove("create_task")\n'
                           '        with self.assertRaises(ValidationError):s.Rules.model_validate(data)\n'
                           '        doc=s.read();data=doc["rules"]\n'
                           '        data["actor_rules"]=[{"actor":"tasks","tool":"create_task","decision":"blocked"}]\n'
                           '        s.save(s.Rules.model_validate(data),doc["etag"])\n'
                           '        self.assertEqual(policy.decision("create_task","tasks"),"blocked")\n'
                           '        with self.assertRaises(HTTPException):s.save(s.Rules.model_validate(data),doc["etag"])\n'
                           '    def test_dry_run_and_exact_approval(self):\n'
                           '        rid=store.new_run("chat","preview",{"dry_run":True})\n'
                           '        action=self.plan(rid)\n'
                           '        self.assertEqual(action["status"],"would_require_approval")\n'
                           '        self.assertTrue(s.previews(rid)[0]["dry"])\n'
                           '        '
                           'self.assertEqual(policy.execute_action(rid,"tasks",{"tool":"create_task","status":"ready","args":{"title":"Study"}},{"create_task"})["status"],"dry_run")\n'
                           '        self.assertEqual(self.tool.count,0)\n'
                           '        normal=store.new_run("chat","normal",{})\n'
                           '        action=self.plan(normal);policy.decide(action["approval_id"],True)\n'
                           '        self.assertEqual(policy.execute_action(normal,"tasks",action,{"create_task"})["status"],"completed")\n'
                           '        policy.execute_action(normal,"tasks",action,{"create_task"})\n'
                           '        self.assertEqual(self.tool.count,1)\n'
                           '    def test_expiry_and_denial(self):\n'
                           '        rid=store.new_run("chat","normal",{})\n'
                           '        action=self.plan(rid);policy.decide(action["approval_id"],True)\n'
                           '        with store.db() as c:c.execute("UPDATE approvals SET deadline=0 WHERE id=?",(action["approval_id"],))\n'
                           '        self.assertEqual(policy.execute_action(rid,"tasks",action,{"create_task"})["status"],"expired")\n'
                           '        denied=self.plan(rid,"second");policy.decide(denied["approval_id"],False)\n'
                           '        self.assertEqual(policy.execute_action(rid,"tasks",denied,{"create_task"})["status"],"rejected")\n'
                           '        self.assertEqual(self.tool.count,0)\n'
                           '    def test_recheck_rule_after_approval(self):\n'
                           '        rid=store.new_run("chat","normal",{})\n'
                           '        action=self.plan(rid);policy.decide(action["approval_id"],True)\n'
                           '        doc=s.read();data=doc["rules"];data["actor_rules"]=[{"actor":"tasks","tool":"create_task","decision":"blocked"}]\n'
                           '        s.save(s.Rules.model_validate(data),doc["etag"])\n'
                           '        self.assertEqual(policy.execute_action(rid,"tasks",action,{"create_task"})["status"],"blocked")\n'
                           '        self.assertEqual(self.tool.count,0)\n'
                           '    def test_prompt_injection_and_file_guard(self):\n'
                           '        rid=store.new_run("chat","normal",{})\n'
                           '        action=policy.plan_action(rid,"x","email","send_email",{"recipient":"example@example.test"},{"send_email"})\n'
                           '        self.assertEqual(action["status"],"blocked")\n'
                           '        self.assertEqual(s.previews(rid)[0]["state"],"blocked")\n'
                           '        class FileArgs(BaseModel):\n'
                           '            path:str\n'
                           '        filetool=SimpleNamespace(name="read_workspace_file",get_input_schema=lambda:FileArgs)\n'
                           '        with patch.object(policy,"get_tools",return_value={"read_workspace_file":filetool}):\n'
                           '            action=policy.plan_action(rid,"file","knowledge","read_workspace_file",{"path":str(self.root/"private.txt")},{"read_workspace_file"})\n'
                           '        self.assertEqual(action["status"],"blocked")\n'
                           '        self.assertTrue(s.audit(event="alert.denied_file_access")["items"])\n'
                           '    def test_audit_search_and_integrity(self):\n'
                           '        store.record("demo",detail={"actor":"local_user"});self.assertEqual(s.audit("local_user")["total"],1)\n'
                           '        self.assertTrue(store.verify_audit()["valid"])\n'
                           '        with store.db() as c:c.execute("UPDATE audit SET detail=\'{}\'")\n'
                           '        self.assertFalse(store.verify_audit()["valid"])\n'
                           '    def test_redaction_and_outbound(self):\n'
                           '        text=privacy.mask("t","Contact me at sample@example.test")\n'
                           '        item=s.redactions()[0]\n'
                           '        with self.assertRaises(HTTPException):s.reveal("t",item["token"],"wrong")\n'
                           '        self.assertEqual(s.reveal("t",item["token"],"REVEAL")["original"],"sample@example.test")\n'
                           '        s.outbound("call","run","general","gemini","test",[SimpleNamespace(content=text,type="human")])\n'
                           '        self.assertEqual(s.outbound_list()[0]["metadata"]["masked_occurrences"],1)\n'
                           '        self.assertNotIn("sample@example.test",str(s.outbound_list()))\n'
                           '    def test_budget_unknown_and_reached(self):\n'
                           '        r={"daily_spend_limit_usd":1}\n'
                           '        with store.db() as c:\n'
                           '            with self.assertRaises(RuntimeError):s.budget(c,r,None,1)\n'
                           '            s.budget(c,r,1,1)\n'
                           '            c.execute("INSERT INTO usage(id,run_id,agent,stamp,estimated_usd,status) VALUES(\'a\',\'r\',\'tasks\',?,1,\'completed\')",(store.now(),))\n'
                           '            with self.assertRaises(RuntimeError):s.budget(c,r,1,1)\n'
                           '    def test_export_and_offline_erase(self):\n'
                           '        with sqlite3.connect(self.root/"assistant.db") as c:\n'
                           '            c.execute("CREATE TABLE tasks(id TEXT)")\n'
                           '            c.execute("INSERT INTO tasks VALUES(\'demo\')")\n'
                           '        (self.root/"api_token").write_text("preserve")\n'
                           '        self.assertEqual(d.export_data()["data"]["assistant.db"]["tasks"][0]["id"],"demo")\n'
                           '        with self.assertRaises(HTTPException):d.prepare("erase",True)\n'
                           '        ticket=d.prepare("ERASE",True)["ticket"]\n'
                           '        self.assertTrue((self.root/"assistant.db").exists())\n'
                           '        with d.server_guard():\n'
                           '            with self.assertRaises(RuntimeError):d.erase(ticket,"ERASE")\n'
                           '        self.assertIn("assistant.db",d.erase(ticket,"ERASE"))\n'
                           '        self.assertTrue((self.root/"api_token").exists())\n'
                           '        with self.assertRaises(ValueError):d.erase(ticket,"ERASE")\n'}

PATCHES = {'app/main.py': [('from app.api.ui_assistants import router as ui_assistants_router',
                  'from app.api.ui_assistants import router as ui_assistants_router\n'
                  'from app.api.ui_trust import router as ui_trust_router\n'
                  'from app.operations.ui_data import server_guard'),
                 ('chat_router, legacy_knowledge_router, ui_knowledge_router, ui_assistants_router,',
                  'chat_router, legacy_knowledge_router, ui_knowledge_router, ui_assistants_router, ui_trust_router,'),
                 ('    setup_logging()\n'
                  '    local_token()\n'
                  '    with store.db():\n'
                  '        pass\n'
                  '    get_graph()  # Initialize the shared SQLite checkpointer before serving requests.\n'
                  '    recover_knowledge_index()\n'
                  '    await job_worker.start()\n'
                  '    try:\n'
                  '        await reminder_scheduler.start()\n'
                  '        try:\n'
                  '            yield\n'
                  '        finally:\n'
                  '            await reminder_scheduler.stop()\n'
                  '    finally:\n'
                  '        await job_worker.stop()\n',
                  '    with server_guard():\n'
                  '        setup_logging()\n'
                  '        local_token()\n'
                  '        with store.db():\n'
                  '            pass\n'
                  '        get_graph()  # Initialize the shared SQLite checkpointer before serving requests.\n'
                  '        recover_knowledge_index()\n'
                  '        await job_worker.start()\n'
                  '        try:\n'
                  '            await reminder_scheduler.start()\n'
                  '            try:\n'
                  '                yield\n'
                  '            finally:\n'
                  '                await reminder_scheduler.stop()\n'
                  '        finally:\n'
                  '            await job_worker.stop()\n')],
 'app/operations/policy.py': [('import yaml', 'import yaml\nfrom app.operations import ui_safety'),
                              ('def rules():\n'
                               '    with Path("safety_rules.yaml").open(encoding="utf-8") as file:\n'
                               '        return yaml.safe_load(file)\n'
                               '\n'
                               '\n'
                               'def decision(name):\n'
                               '    policy = rules()\n'
                               '    if name in policy["blocked"]:\n'
                               '        return "blocked"\n'
                               '    if name in policy["approval"]:\n'
                               '        return "approval"\n'
                               '    return "allow" if name in policy["allow"] else "blocked"\n'
                               '\n'
                               '\n',
                               'def rules():\n    return ui_safety.read()["rules"]\n\n\ndef decision(name, agent=None):\n    return ui_safety.decision(rules(),name,agent)\n\n\n'),
                              ('def expiry():\n'
                               '    with db() as conn:\n'
                               '        conn.execute("""\n'
                               "            UPDATE approvals SET status='expired'\n"
                               "            WHERE status='pending' AND deadline<=?\n"
                               '        """, (now(),))\n'
                               '\n'
                               '\n',
                               'def expiry():\n'
                               '    with db() as conn:\n'
                               '        conn.execute("BEGIN IMMEDIATE")\n'
                               '        rows=conn.execute("SELECT id,run_id FROM approvals WHERE status IN (\'pending\',\'approved\') AND deadline<=?",(now(),)).fetchall()\n'
                               '        conn.execute("UPDATE approvals SET status=\'expired\' WHERE status IN (\'pending\',\'approved\') AND deadline<=?",(now(),))\n'
                               '    for row in rows:\n'
                               '        record("approval.expired",row["run_id"],{"approval_id":row["id"],"decision":"denied"})\n'
                               '\n'
                               '\n'),
                              ('def plan_action(run_id, key, agent, name, args, allowed, dry_run=False):\n'
                               '    tool = get_tools().get(name)\n'
                               '    mode = decision(name)\n'
                               '    if not tool or name not in allowed or mode == "blocked":\n'
                               '        return {"status": "blocked", "tool": name}\n'
                               '    try:\n'
                               '        args = validate_args(tool, args)\n'
                               '    except Exception:\n'
                               '        return {"status": "invalid", "tool": name}\n'
                               '    result = {"status": "ready", "tool": name, "args": args}\n'
                               '    if mode == "approval":\n'
                               '        if dry_run:\n'
                               '            result["status"] = "would_require_approval"\n'
                               '        else:\n'
                               '            result["approval_id"] = make_approval(run_id, key, agent, name, args)\n'
                               '            result["status"] = "awaiting_approval"\n'
                               '    elif dry_run:\n'
                               '        result["status"] = "would_execute"\n'
                               '    return result\n'
                               '\n'
                               '\n',
                               'def plan_action(run_id, key, agent, name, args, allowed, dry_run=False):\n'
                               '    dry_run = dry_run or ui_safety.dry_run(run_id)\n'
                               '    with ui_safety.LOCK:\n'
                               '        mode = decision(name, agent)\n'
                               '        reason = ""\n'
                               '        if mode == "blocked" or name not in allowed:\n'
                               '            result = {"status": "blocked", "tool": name}\n'
                               '            reason = "Blocked by global rule or assistant scope"\n'
                               '        else:\n'
                               '            tool = get_tools().get(name)\n'
                               '            if not tool:\n'
                               '                result = {"status": "blocked", "tool": name}\n'
                               '                reason = "Tool unavailable"\n'
                               '            else:\n'
                               '                try:\n'
                               '                    args = validate_args(tool, args)\n'
                               '                except Exception:\n'
                               '                    result = {"status": "invalid", "tool": name}\n'
                               '                    reason = "Invalid tool arguments"\n'
                               '                else:\n'
                               '                    reason = ui_safety.path_reason(name, args)\n'
                               '                    if reason:\n'
                               '                        result = {"status": "blocked", "tool": name}\n'
                               '                    else:\n'
                               '                        result = {"status": "ready", "tool": name, "args": args}\n'
                               '                        reason = "Allowed by current policy"\n'
                               '                        if mode == "approval":\n'
                               '                            reason = "User decision required before execution"\n'
                               '                            if dry_run:\n'
                               '                                result["status"] = "would_require_approval"\n'
                               '                            else:\n'
                               '                                result["approval_id"] = make_approval(run_id, key, agent, name, args)\n'
                               '                                result["status"] = "awaiting_approval"\n'
                               '                        elif dry_run:\n'
                               '                            result["status"] = "would_execute"\n'
                               '        ui_safety.record_plan(run_id,key,agent,name,args if isinstance(args,dict) else {},result,dry_run,mode,reason)\n'
                               '        return result\n'
                               '\n'
                               '\n'),
                              ('def execute_action(run_id, agent, action, allowed):\n    name = action["tool"]\n    mode = decision(name)',
                               'def execute_action(run_id, agent, action, allowed):\n'
                               '    with ui_safety.LOCK:\n'
                               '        if ui_safety.dry_run(run_id):\n'
                               '            return {"status": "dry_run", "reason": "Dry-run ledger prevents tool execution"}\n'
                               '        if action["tool"] not in allowed or decision(action["tool"],agent)=="blocked":\n'
                               '            record("policy.blocked",run_id,{"actor":agent,"tool":action["tool"],"decision":"blocked","reason":"Current policy"})\n'
                               '            return {"status":"blocked","reason":"Current policy"}\n'
                               '        reason=ui_safety.path_reason(action["tool"],action.get("args",{}))\n'
                               '        if reason:\n'
                               '            record("alert.denied_file_access",run_id,{"actor":agent,"tool":action["tool"],"reason":reason})\n'
                               '            return {"status":"blocked","reason":reason}\n'
                               '        return _execute_action(run_id,agent,action,allowed)\n'
                               '\n'
                               '\n'
                               'def _execute_action(run_id, agent, action, allowed):\n'
                               '    name = action["tool"]\n'
                               '    mode = decision(name,agent)'),
                              ('        count = conn.execute("SELECT COUNT(*) FROM usage WHERE stamp>=?",',
                               '        ui_safety.budget(conn,policy,policy.get("input_usd_per_million"),policy.get("output_usd_per_million"))\n'
                               '        count = conn.execute("SELECT COUNT(*) FROM usage WHERE stamp>=?",'),
                              ('        reply = model.invoke(messages)',
                               '        ui_safety.outbound(call_id,run_id,agent,None,None,messages)\n        reply = model.invoke(messages)')],
 'app/operations/model_runtime.py': [('from app.operations import store, policy, chat_control', 'from app.operations import store, policy, chat_control, ui_safety'),
                                     ('        schema(conn);conn.execute("BEGIN IMMEDIATE")\n        if conn.execute("SELECT COUNT(*) FROM usage WHERE stamp>=?",',
                                      '        schema(conn);conn.execute("BEGIN IMMEDIATE")\n'
                                      '        ui_safety.budget(conn,rules,spec.get("input_rate"),spec.get("output_rate"))\n'
                                      '        if conn.execute("SELECT COUNT(*) FROM usage WHERE stamp>=?",'),
                                     ('        reply=model.invoke(messages)',
                                      '        ui_safety.outbound(cid,run_id,agent,spec.get("provider"),spec.get("model"),messages)\n        reply=model.invoke(messages)')],
 'frontend/src/App.tsx': [("import {MemoryPage} from './features/assistants/MemoryPage';",
                           "import {MemoryPage} from './features/assistants/MemoryPage';\n"
                           "import {ApprovalsPage} from './features/trust/ApprovalsPage';\n"
                           "import {RulesPage} from './features/trust/RulesPage';\n"
                           "import {AuditPage} from './features/trust/AuditPage';\n"
                           "import {PrivacyPage} from './features/trust/PrivacyPage';"),
                          ("{groups.flatMap(g=>[...g[1]]).filter(l=>!['/settings','/tasks','/notes','/calendar','/files','/chat','/jobs','/reminders','/briefing','/uploads','/models','/usage','/assistants','/documents','/index','/ask','/sources','/quality','/runs','/memory'].includes(l[1]))",
                           '<Route path="approvals" element={<ApprovalsPage/>}/><Route path="rules" element={<RulesPage/>}/><Route path="audit" element={<AuditPage/>}/><Route '
                           'path="privacy" element={<PrivacyPage/>}/>\n'
                           '    '
                           "{groups.flatMap(g=>[...g[1]]).filter(l=>!['/settings','/tasks','/notes','/calendar','/files','/chat','/jobs','/reminders','/briefing','/uploads','/models','/usage','/assistants','/documents','/index','/ask','/sources','/quality','/runs','/memory','/approvals','/rules','/audit','/privacy'].includes(l[1]))")],
 'frontend/src/features/records/WindowedList.tsx': [("import type {RecordItem} from './types';\n", ''),
                                                    ('export function '
                                                     'WindowedList({items,render,resetKey}:{items:RecordItem[];render:(item:RecordItem)=>ReactNode;resetKey:string})',
                                                     'export function WindowedList<T extends '
                                                     '{id:string}>({items,render,resetKey}:{items:T[];render:(item:T)=>ReactNode;resetKey:string})')],
 'frontend/src/features/operations/operationsApi.ts': [('export interface Approval {id:string;tool:string;args:Record<string,unknown>;status:string}',
                                                        'export interface Approval '
                                                        '{id:string;tool:string;args:Record<string,unknown>;status:string;agent:string;run_id:string;deadline:number;result:unknown}')],
 'frontend/src/features/operations/ChatPage.tsx': [("import {RunDetails,assistantOptions} from '../models/ModelPages';",
                                                    "import {RunDetails,assistantOptions} from '../models/ModelPages';\n"
                                                    "import {ActionPreviews,ApprovalDialog} from '../trust/ApprovalsPage';"),
                                                   ('const [stop]=useStopMutation(),[decide,{isLoading:deciding}]=useDecideMutation();',
                                                    "const [stop]=useStopMutation();const [review,setReview]=useState('');"),
                                                   ('useStopMutation,useDecideMutation,err', 'useStopMutation,err'),
                                                   (' async function approval(a:string,approve:boolean){try{await decide({id:a,approve}).unwrap();void '
                                                    'check()}catch(e){setError(err(e))}}',
                                                    ' const reviewItem=info?.pending_approvals.find(a=>a.id===review);'),
                                                   ('{info?.pending_approvals.map(a=><section className="card" key={a.id}><strong>Approval required: '
                                                    '{a.tool}</strong><pre>{JSON.stringify(a.args,null,2)}</pre><div className={styles.actions}><button disabled={deciding} '
                                                    'onClick={()=>void approval(a.id,true)}>Approve</button><button disabled={deciding} onClick={()=>void '
                                                    'approval(a.id,false)}>Reject</button></div></section>)}',
                                                    '{info?.pending_approvals.map(a=><section className="card" key={a.id}><strong>Approval required: {a.tool}</strong><button '
                                                    'onClick={()=>setReview(a.id)}>Review proposal</button></section>)}\n'
                                                    " {reviewItem&&<ApprovalDialog key={reviewItem.id} item={reviewItem} now={Date.now()/1000} onClose={()=>{setReview('');void "
                                                    'check()}}/>}\n'
                                                    ' {view.run_id&&<ActionPreviews id={view.run_id}/>}'),
                                                   (' Dry run (preview tool actions; no writes)</label>',
                                                    ' Dry run (preview tool actions; no writes)</label>{dryRun&&<p role="status">Dry-run active — tools will not execute; model '
                                                    'calls may still incur cost.</p>}')],
 'frontend/src/features/assistants/RunPages.tsx': [("import {Failure} from './ArtifactPages';",
                                                    "import {Failure} from './ArtifactPages';\nimport {ActionPreviews} from '../trust/ApprovalsPage';"),
                                                   ('<Timeline r={r}/>', '<Timeline r={r}/><ActionPreviews id={r.id}/>')]}

def safe(root, rel):
    p=root/rel
    if p.is_symlink() or any(x.is_symlink() for x in p.parents if x!=root):
        raise ValueError("Symbolic links not supported: "+rel)
    return p

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",default=".")
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    root=Path(args.root).resolve()
    required=["app/main.py","app/api/ui_settings.py","app/api/ui_records.py","app/api/ui_calendar.py","app/api/ui_files.py","app/api/ui_operations.py","app/api/ui_models.py","app/api/ui_knowledge.py","app/api/ui_assistants.py","frontend/src/features/records/RecordsPage.tsx","frontend/src/App.tsx","frontend/src/api/api.ts","frontend/package.json"]
    if not all((root/n).is_file() for n in required):
        parser.error("Install Lumi milestone 7 first.")
    planned={}
    try:
        for name,content in FILES.items():
            p=safe(root,name)
            if p.exists():
                if not p.is_file() or p.read_text(encoding="utf-8")!=content:
                    raise ValueError("Conflicting file: "+name+"; no files written.")
                print("UNCHANGED",name)
            else:
                planned[p]=content
                print("NEW",name)
        for name,hunks in PATCHES.items():
            p=safe(root,name)
            current=p.read_text(encoding="utf-8")
            updated=current
            for before,after in hunks:
                if after in updated:continue
                if updated.count(before)!=1:
                    raise ValueError("Could not uniquely patch "+name+"; no files written. Share the file.")
                updated=updated.replace(before,after,1)
            if updated!=current:
                planned[p]=updated
                print("PATCH",name)
            else: print("UNCHANGED",name)
        backup_root=safe(root,".lumi_m8_backup")
        if backup_root.exists() and not backup_root.is_dir():
            raise ValueError("Invalid backup directory")
    except (ValueError,OSError) as e:
        parser.error(str(e))
    if not args.apply:
        print("Preview only. Use --apply to install.")
        return
    backup=backup_root/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    for p in planned:
        if p.exists():
            destination=backup/p.relative_to(root)
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p,destination)
    for p,content in planned.items():
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content,encoding="utf-8")
    print("Installed",len(planned),"files.")
    if backup.exists():print("Original sources backed up to",backup)
    print("Read frontend/docs/M8-safety-trust.md. No new dependencies.")
if __name__=="__main__":main()
