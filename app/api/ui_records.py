"""M2 UI record API using the existing assistant.db schema and history.
Metadata and idempotency are additive tables; all writes are one SQLite transaction.
"""
import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from app.core.config import config

router = APIRouter(prefix="/api/ui/records", tags=["UI records"])
Kind = Literal["tasks", "notes"]
View = Literal["active", "archived", "trash"]


class TaskData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    status: Literal["todo", "in_progress", "completed"] = "todo"
    priority: Literal["low", "medium", "high"] = "medium"
    due_date: AwareDatetime | None = None
    project: str = Field(default="", max_length=100)


class NoteData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    content: str = ""
    pinned: bool = False


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    action: Literal["create", "update", "delete", "archive", "unarchive", "restore_deleted", "restore_version"]
    record_id: str | None = None
    expected_version: int | None = Field(default=None, ge=1)
    restore_version: int | None = Field(default=None, ge=1)
    data: dict = Field(default_factory=dict)


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def database(write=False):
    path = config.settings.data_dir / "assistant.db"
    if not path.is_file():
        raise HTTPException(503, "Initialize the existing assistant database first")
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")
        # Additive, does not alter existing tables or Alembic history.
        conn.execute("CREATE TABLE IF NOT EXISTS ui_record_meta (kind TEXT NOT NULL, record_id TEXT NOT NULL, project TEXT NOT NULL DEFAULT '', pinned INTEGER NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(kind,record_id))")
        conn.execute("CREATE TABLE IF NOT EXISTS ui_record_requests (id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, response TEXT NOT NULL)")
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def view_row(row):
    d = dict(row)
    d["pinned"] = bool(d["pinned"])
    d["archived"] = bool(d["archived"])
    return d


def query_base(kind):
    # kind is a Literal validated by FastAPI; no user-controlled SQL identifiers.
    if kind not in ("tasks", "notes"):
        raise HTTPException(404, "Unknown record type")
    return f"SELECT r.*, COALESCE(m.project,'') AS project, COALESCE(m.pinned,0) AS pinned, COALESCE(m.archived,0) AS archived FROM {kind} r LEFT JOIN ui_record_meta m ON m.kind='{kind}' AND m.record_id=r.id"


def get_record(conn, kind, record_id):
    row = conn.execute(query_base(kind) + " WHERE r.id=?", (record_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Record not found")
    return view_row(row)


def escaped_like(value):
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@router.get("/{kind}")
def records(kind: Kind, view: View = "active", q: str = Query("", max_length=200),
            sort: Literal["updated", "title", "created", "due", "priority"] = "updated",
            direction: Literal["asc", "desc"] = "desc",
            status: Literal["", "todo", "in_progress", "completed"] = "",
            priority: Literal["", "low", "medium", "high"] = "",
            project: str = Query("", max_length=100), pinned: bool = False,
            limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    clauses = {"active": ["r.deleted_at IS NULL", "COALESCE(m.archived,0)=0"],
               "archived": ["r.deleted_at IS NULL", "COALESCE(m.archived,0)=1"],
               "trash": ["r.deleted_at IS NOT NULL"]}[view]
    values = []
    if q.strip():
        other = "description" if kind == "tasks" else "content"
        clauses.append(f"(r.title LIKE ? ESCAPE '\\' OR r.{other} LIKE ? ESCAPE '\\')")
        values.extend([escaped_like(q.strip())] * 2)
    if kind == "tasks":
        for field, val in (("status", status), ("priority", priority)):
            if val:
                clauses.append(f"r.{field}=?")
                values.append(val)
        if project:
            clauses.append("COALESCE(m.project,'')=?")
            values.append(project)
    elif pinned:
        clauses.append("COALESCE(m.pinned,0)=1")
    sort_key = {"updated":"r.updated_at","title":"r.title COLLATE NOCASE","created":"r.created_at",
                "due":"r.due_date" if kind=="tasks" else "r.updated_at",
                "priority":"CASE r.priority WHEN 'high' THEN 3 WHEN 'medium' THEN 2 ELSE 1 END" if kind=="tasks" else "r.updated_at"}[sort]
    # Keep pinned notes first, then selected sort; stable tie breaker.
    order = ("COALESCE(m.pinned,0) DESC," if kind=="notes" and view=="active" else "") + sort_key + " " + direction.upper() + ",r.id ASC"
    sql = query_base(kind) + " WHERE " + " AND ".join(clauses)
    with database() as conn:
        total = conn.execute("SELECT COUNT(*) FROM ("+sql+")", values).fetchone()[0]
        items = [view_row(r) for r in conn.execute(sql+" ORDER BY "+order+" LIMIT ? OFFSET ?", (*values,limit,offset))]
    return {"items":items,"total":total,"limit":limit,"offset":offset,"trash_retention_days":30}


@router.get("/{kind}/{record_id}")
def detail(kind: Kind, record_id: str):
    with database() as conn:
        return get_record(conn,kind,record_id)


@router.get("/{kind}/{record_id}/history")
def history(kind: Kind, record_id: str):
    with database() as conn:
        get_record(conn,kind,record_id)
        result=[]
        for row in conn.execute("SELECT * FROM change_history WHERE entity_type=? AND entity_id=? ORDER BY version DESC",(kind,record_id)):
            item=dict(row);item["snapshot"]=json.loads(item["snapshot"]);result.append(item)
        return result


def validated(kind, data):
    try:
        obj=(TaskData if kind=="tasks" else NoteData).model_validate(data)
        result=obj.model_dump()
        result["title"]=result["title"].strip()
        if not result["title"]:
            raise ValueError("Title required")
        if kind=="tasks" and result["due_date"]:
            result["due_date"]=result["due_date"].astimezone(timezone.utc).isoformat()
        return result
    except (ValidationError, ValueError):
        raise HTTPException(422,"Invalid record fields; check title, status, priority and due date")


def metadata(conn,kind,rid,project,pinned,archived):
    conn.execute("INSERT INTO ui_record_meta VALUES(?,?,?,?,?) ON CONFLICT(kind,record_id) DO UPDATE SET project=excluded.project,pinned=excluded.pinned,archived=excluded.archived",
                 (kind,rid,project,int(pinned),int(archived)))


def add_history(conn,kind,item,action):
    conn.execute("INSERT INTO change_history(id,entity_type,entity_id,version,action,snapshot,source,created_at) VALUES(?,?,?,?,?,?,?,?)",
                 (str(uuid4()),kind,item["id"],item["version"],action,json.dumps(item,ensure_ascii=False),"user",now()))


def change(kind,command):
    if kind not in ("tasks","notes"):
        raise HTTPException(404,"Unknown record type")
    key=str(command.request_id)
    fingerprint=hashlib.sha256(json.dumps([kind,command.model_dump(mode="json")],sort_keys=True).encode()).hexdigest()
    with database(write=True) as conn:
        prior=conn.execute("SELECT fingerprint,response FROM ui_record_requests WHERE id=?",(key,)).fetchone()
        if prior is not None:
            if prior["fingerprint"]!=fingerprint:
                raise HTTPException(409,"Request key has already been used for a different action")
            return json.loads(prior["response"]),False
        action=command.action
        stamp=now()
        if action=="create":
            if command.record_id is not None or command.expected_version is not None:
                raise HTTPException(422,"Create does not take a record ID or version")
            rid=str(uuid4())
            data=validated(kind,command.data)
            project=data.pop("project","");pinned=data.pop("pinned",False);archived=False
            data.update(id=rid,created_at=stamp,updated_at=stamp,version=1,deleted_at=None)
            cols=list(data)
            conn.execute(f"INSERT INTO {kind} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",tuple(data.values()))
        else:
            if command.record_id is None or command.expected_version is None:
                raise HTTPException(422,"Record ID and expected version are required")
            rid=command.record_id
            current=get_record(conn,kind,rid)
            if current["version"]!=command.expected_version:
                raise HTTPException(409,detail={"message":"Record changed elsewhere","current":current})
            project=current["project"];pinned=current["pinned"];archived=current["archived"]
            deleted=current["deleted_at"]
            data={}
            if action=="update":
                if deleted is not None:
                    raise HTTPException(409,"Restore this record before editing it")
                data=validated(kind,command.data)
                project=data.pop("project","");pinned=data.pop("pinned",False)
            elif action=="delete":
                if deleted is not None: raise HTTPException(409,"Already in trash")
                deleted=stamp
            elif action=="archive":
                if deleted is not None: raise HTTPException(409,"Restore from trash first")
                archived=True
            elif action=="unarchive":
                if deleted is not None: raise HTTPException(409,"Restore from trash first")
                archived=False
            elif action=="restore_deleted":
                if deleted is None: raise HTTPException(409,"Record is not in trash")
                deleted=None;archived=False
            elif action=="restore_version":
                old=conn.execute("SELECT snapshot FROM change_history WHERE entity_type=? AND entity_id=? AND version=?",(kind,rid,command.restore_version)).fetchone()
                if old is None: raise HTTPException(404,"Historical version not found")
                snapshot=json.loads(old["snapshot"])
                fields=("title","description","priority","status","due_date","project") if kind=="tasks" else ("title","content","pinned")
                desired={k:snapshot[k] for k in fields if k in snapshot}
                # Legacy snapshots did not track UI metadata: preserve current value.
                if kind=="tasks": desired.setdefault("project",project)
                else: desired.setdefault("pinned",pinned)
                data=validated(kind,desired)
                project=data.pop("project","");pinned=data.pop("pinned",False)
                deleted=None;archived=False
            data.update(updated_at=stamp,version=current["version"]+1,deleted_at=deleted)
            conn.execute(f"UPDATE {kind} SET "+",".join(k+"=?" for k in data)+" WHERE id=? AND version=?",
                         (*data.values(),rid,current["version"]))
        metadata(conn,kind,rid,project,pinned,archived)
        item=get_record(conn,kind,rid)
        add_history(conn,kind,item,action)
        conn.execute("INSERT INTO ui_record_requests VALUES(?,?,?)",(key,fingerprint,json.dumps(item,ensure_ascii=False)))
    return item,True


@router.post("/{kind}/commands")
def commands(kind: Kind, command: Command):
    item, fresh=change(kind,command)
    if fresh:
        # Same existing event bus, after commit. Observers cannot undo the transaction.
        from app.services.event_bus import event_bus
        suffix={"create":"created","delete":"deleted","restore_deleted":"restored","restore_version":"restored"}.get(command.action,"updated")
        event_bus.publish(f"{kind}.{suffix}",{"id":item["id"]})
    return item
