"""M4 extensions: revision-safe reminder edits and resumable local uploads."""
import hashlib
import os
import re
import sqlite3
import tempfile
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from app.core.config import config
from app.api import ui_files
from app.reminders import service, storage, recurrence
from app.reminders.schemas import ReminderCreate

router=APIRouter(prefix="/api/ui",tags=["UI operations"])
MAX_SIZE=20*1024*1024
CHUNK=256*1024
TYPES={".txt",".md",".csv",".json",".pdf",".xlsx",".docx"}

class ReminderEdit(ReminderCreate):
    revision:int=Field(ge=0)

@router.patch("/reminders/{rid}")
def edit_reminder(rid:str, data:ReminderEdit):
    stamp=service.clock()
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT * FROM scheduled_reminders WHERE id=?",(rid,)).fetchone()
        if not row:raise HTTPException(404,"Reminder not found")
        if row["revision"]!=data.revision or row["status"]!="active":
            raise HTTPException(409,"Schedule changed; refresh before editing")
        if row["kind"]=="calendar":
            raise HTTPException(422,"Calendar-linked reminders follow their event; edit the event instead")
        repeat="daily" if row["kind"]=="briefing" else data.repeat
        # Delivery history has a unique occurrence index. Preserve the old counter
        # by starting a new generation as a separate schedule in one transaction.
        # A new ID preserves prior delivery history and avoids reused occurrence IDs.
        new_id=service.new_id()
        wall,fold=recurrence.anchor(data.due_at,data.timezone)
        conn.execute("UPDATE scheduled_reminders SET status='cancelled',next_at=NULL,updated_at=?,revision=revision+1 WHERE id=?",(stamp,rid))
        conn.execute("""INSERT INTO scheduled_reminders(id,kind,title,message,timezone,anchor_local,anchor_fold,
                     repeat_rule,missed_policy,next_at,created_at,updated_at,fingerprint)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (new_id,row["kind"],data.title,data.message,data.timezone,wall,fold,repeat,data.missed_policy,
                      int(data.due_at.timestamp()),stamp,stamp,"edited:"+rid))
        service.history(conn,rid,"rescheduled",stamp,{"replacement_id":new_id})
        service.history(conn,new_id,"created",stamp,{"replaces":rid})
    return service.get_reminder(new_id)

@contextmanager
def db():
    path=config.settings.data_dir/"ui_uploads.db"
    path.parent.mkdir(parents=True,exist_ok=True)
    conn=sqlite3.connect(path,timeout=10)
    conn.row_factory=sqlite3.Row
    try:
        conn.executescript("""CREATE TABLE IF NOT EXISTS uploads
          (id TEXT PRIMARY KEY,name TEXT NOT NULL,folder TEXT NOT NULL,size INTEGER NOT NULL,
          sha256 TEXT NOT NULL,received INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'uploading',path TEXT);
          CREATE TABLE IF NOT EXISTS upload_chunks(id TEXT NOT NULL,offset INTEGER NOT NULL,data BLOB NOT NULL,
          PRIMARY KEY(id,offset));""")
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:conn.close()

def row(conn,uid):
    r=conn.execute("SELECT * FROM uploads WHERE id=?",(uid,)).fetchone()
    if not r:raise HTTPException(404,"Upload not found")
    return dict(r)

class UploadCreate(BaseModel):
    model_config=ConfigDict(extra="forbid")
    name:str=Field(min_length=1,max_length=150)
    folder:str=Field(min_length=1,max_length=1000)
    size:int=Field(gt=0,le=MAX_SIZE)
    sha256:str=Field(pattern="^[a-f0-9]{64}$")

def grant(folder):
    p=ui_files.allowed(folder,ui_files.read_rules(),"write")
    if not p.is_dir():raise HTTPException(422,"Choose an existing writable folder")
    return p

@router.get("/uploads")
def uploads():
    with db() as conn:return [dict(r) for r in conn.execute("SELECT * FROM uploads ORDER BY rowid DESC LIMIT 100")]

@router.post("/uploads",status_code=201)
def create_upload(data:UploadCreate):
    name=data.name
    if not re.fullmatch(r"[\w .()-]+",name) or name.endswith((".", " ")) or name in {".",".."}:
        raise HTTPException(422,"Unsupported filename; use letters, numbers, spaces, dots or hyphens")
    if Path(name).suffix.lower() not in TYPES:
        raise HTTPException(415,"Only TXT, MD, CSV, JSON, PDF, XLSX and DOCX are accepted")
    with ui_files.LOCK:
        folder=grant(data.folder)
        uid=str(uuid4())
        with db() as conn:
            total=conn.execute("SELECT COALESCE(SUM(size),0) FROM uploads WHERE status IN ('uploading','paused')").fetchone()[0]
            if total+data.size>100*1024*1024:raise HTTPException(409,"Pending upload quota exceeded; cancel unused uploads")
            conn.execute("INSERT INTO uploads(id,name,folder,size,sha256) VALUES(?,?,?,?,?)",(uid,name,str(folder),data.size,data.sha256))
            return row(conn,uid)

@router.get("/uploads/{uid}")
def get_upload(uid:str):
    with db() as conn:return row(conn,uid)

def append_chunk(uid,offset,data):
    if offset<0 or not 0<len(data)<=CHUNK:raise HTTPException(422,"Invalid chunk")
    with ui_files.LOCK,db() as conn:
        r=row(conn,uid);grant(r["folder"])
        if r["status"]!="uploading":raise HTTPException(409,"Upload not active")
        if offset<r["received"]:
            old=conn.execute("SELECT data FROM upload_chunks WHERE id=? AND offset=?",(uid,offset)).fetchone()
            if old and old["data"]==data:return r
            raise HTTPException(409,"Chunk differs; reload upload offset")
        if offset!=r["received"] or offset+len(data)>r["size"]:raise HTTPException(409,"Invalid offset; reload upload")
        conn.execute("INSERT INTO upload_chunks VALUES(?,?,?)",(uid,offset,data))
        conn.execute("UPDATE uploads SET received=received+? WHERE id=?",(len(data),uid))
        return row(conn,uid)

@router.put("/uploads/{uid}/chunk")
async def chunk(uid:str,offset:int,request:Request):
    data=bytearray()
    async for part in request.stream():
        data.extend(part)
        if len(data)>CHUNK:raise HTTPException(413,"Chunk exceeds 256 KiB")
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(append_chunk,uid,offset,bytes(data))

@router.post("/uploads/{uid}/{action}")
def upload_action(uid:str,action:str):
    with ui_files.LOCK,db() as conn:
        r=row(conn,uid)
        status=r["status"]
        if action=="cancel" and status in {"uploading","paused","cancelled"}:
            conn.execute("DELETE FROM upload_chunks WHERE id=?",(uid,))
            conn.execute("UPDATE uploads SET status='cancelled',received=0 WHERE id=?",(uid,))
        elif action=="pause" and status in {"uploading","paused"}:
            conn.execute("UPDATE uploads SET status='paused' WHERE id=?",(uid,))
        elif action=="resume" and status in {"paused","uploading"}:
            grant(r["folder"]);conn.execute("UPDATE uploads SET status='uploading' WHERE id=?",(uid,))
        elif action=="finish":
            if status=="completed":return r
            if status!="uploading" or r["received"]!=r["size"]:raise HTTPException(409,"Upload incomplete or paused")
            folder=grant(r["folder"])
            destination=folder/(uid+"-"+r["name"])
            if ui_files.allowed(str(destination),ui_files.read_rules(),"write")!=destination:
                raise HTTPException(403,"Destination not permitted")
            tmp=None
            try:
                digest=hashlib.sha256()
                with tempfile.NamedTemporaryFile(dir=folder,delete=False) as out:
                    tmp=out.name
                    for part in conn.execute("SELECT data FROM upload_chunks WHERE id=? ORDER BY offset",(uid,)):
                        digest.update(part[0]);out.write(part[0])
                    out.flush();os.fsync(out.fileno())
                if digest.hexdigest()!=r["sha256"]:raise HTTPException(409,"File checksum mismatch; cancel and reselect file")
                # Unique filename and atomic publication without overwriting an existing file.
                try:os.link(tmp,destination)
                except FileExistsError:
                    if destination.is_symlink() or not destination.is_file() or destination.stat().st_size!=r["size"] or hashlib.sha256(destination.read_bytes()).hexdigest()!=r["sha256"]:
                        raise HTTPException(409,"Destination already exists with different content")
                conn.execute("UPDATE uploads SET status='completed',path=? WHERE id=?",(str(destination),uid))
                conn.execute("DELETE FROM upload_chunks WHERE id=?",(uid,))
            except OSError as exc:raise HTTPException(409,"Cannot publish file atomically on this folder's filesystem") from exc
            finally:
                if tmp and os.path.exists(tmp):os.unlink(tmp)
        else:raise HTTPException(409,"Action not allowed for this upload state")
        return row(conn,uid)
