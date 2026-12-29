"""Export known local tables. Erasure is deliberately offline, with a one-use plan."""
import base64
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from fastapi import HTTPException
from app.core.config import config

DBS=("assistant.db","operations.db","checkpoints.db","reminders.db","ui_knowledge.db","ui_uploads.db")
SUFFIXES=("","-wal","-shm","-journal")
EXPORT_TABLES={
 "assistant.db":{"tasks","events","notes","conversations","messages","workflows","memories","documents","change_history","ui_record_meta"},
 "operations.db":{"runs","audit","approvals","usage","feedback","custom_agents","chat_threads","ui_artifacts","ui_meeting_tasks","ui_run_lineage","ui_run_preference","ui_memory_meta","ui_memory_origins","ui_action_previews","ui_outbound","ui_model_attempts","ui_action_results","ui_workflows","ui_workflow_versions","ui_workflow_checks","ui_workflow_triggers","ui_trigger_events","ui_trigger_claims","ui_workflow_starts","ui_plugins","ui_tool_switches","ui_diagnostics_settings","ui_diagnostics_reports","ui_system_state","ui_quality_runs"},
 "reminders.db":None,"ui_knowledge.db":{"questions","evaluations","judgments"},"ui_uploads.db":{"uploads"}
}
MAX_EXPORT_BYTES=20*1024*1024

def root():
    p=Path(config.settings.data_dir).resolve();p.mkdir(parents=True,exist_ok=True);return p

def checked(name):
    p=root()/name
    if p.is_symlink() or p.resolve().parent!=root() or (p.exists() and not p.is_file()):
        raise HTTPException(409,"Unsafe database path; stop and inspect local data directory")
    return p

def inventory():
    return [{"name":name+suffix,"bytes":p.stat().st_size} for name in DBS for suffix in SUFFIXES
            if (p:=checked(name+suffix)).exists()]

@contextmanager
def server_guard():
    """OS-level exclusive lock, released after server exits or crashes."""
    p=checked(".lumi-db.lock")
    f=p.open("a+b")
    locked=False
    try:
        f.seek(0,2)
        if f.tell()==0:f.write(b"0");f.flush()
        f.seek(0)
        try:
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            locked=True
        except OSError:raise RuntimeError("Another Lumi server or erase process is active. Stop it first.")
        yield
    finally:
        if locked:
            f.seek(0)
            if os.name=="nt":
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_UN)
        f.close()

def export_data():
    # No raw checkpoint binaries, upload chunks, PII mapping table, config or keys.
    data={};size=0
    for name,allowed in EXPORT_TABLES.items():
        path=checked(name)
        if not path.exists():continue
        conn=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=3)
        conn.row_factory=sqlite3.Row
        try:
            conn.execute("BEGIN")
            tables=[r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            selected={}
            for table in tables:
                if allowed is not None and table not in allowed:continue
                safe='"'+table.replace('"','""')+'"'
                rows=[]
                for r in conn.execute("SELECT * FROM "+safe):
                    item={k:(v if not isinstance(v,bytes) else {"base64":base64.b64encode(v).decode()}) for k,v in dict(r).items()}
                    size+=len(json.dumps(item,ensure_ascii=False).encode("utf-8"))
                    if size>MAX_EXPORT_BYTES:raise HTTPException(413,"Export exceeds 20 MiB; use an offline SQLite export")
                    rows.append(item)
                selected[table]=rows
            data[name]=selected
        finally:conn.close()
    return {"format":"lumi-local-records-v1","created":int(time.time()),"data":data,
            "excluded":["raw checkpoint binaries","cached knowledge text and document metadata","pii mapping table","upload chunks","configuration and API credentials","workspace files"],"warning":"Export contains private records and may contain personal data or secrets entered in content."}

def prepare(confirmation,acknowledged):
    if confirmation!="ERASE" or not acknowledged:raise HTTPException(422,"Type ERASE and confirm permanent database removal")
    names=[r["name"] for r in inventory()]
    token=secrets.token_urlsafe(24)
    plan={"token":token,"expires":int(time.time())+900,"names":names}
    path=checked(".lumi-erase-plan.json");temp=None
    try:
        with NamedTemporaryFile(mode="w",encoding="utf-8",dir=root(),delete=False) as f:
            json.dump(plan,f);temp=f.name
        os.replace(temp,path)
    finally:
        if temp and os.path.exists(temp):os.unlink(temp)
    return {"ticket":token,"expires":plan["expires"],"files":names}

def erase(ticket,confirmation):
    if confirmation!="ERASE":raise ValueError("Exact ERASE confirmation required")
    with server_guard():
        path=checked(".lumi-erase-plan.json")
        if not path.is_file():raise ValueError("No erase plan; prepare it from the UI")
        plan=json.loads(path.read_text(encoding="utf-8"))
        if not secrets.compare_digest(str(plan.get("token","")),ticket) or plan.get("expires",0)<time.time():raise ValueError("Invalid or expired erase ticket")
        allowed={n+s for n in DBS for s in SUFFIXES}
        if not set(plan.get("names",[]))<=allowed:raise ValueError("Invalid erase plan")
        # SQLite may create sidecars between preparation and shutdown; erase all known sidecars.
        paths=[checked(n+s) for n in DBS for s in SUFFIXES]
        path.unlink()  # Consume ticket before destructive work.
        deleted=[]
        for p in paths:
            if p.exists():
                try:p.unlink();deleted.append(p.name)
                except OSError as e:raise RuntimeError("Partial erase; removed: "+", ".join(deleted)+"; could not remove "+p.name) from e
        return deleted
