"""Use the existing memories table, with provenance and explicit conflict resolution."""
import json
from contextvars import ContextVar
from uuid import uuid4
from fastapi import HTTPException
from app.api.ui_records import database, now

RUN=ContextVar("memory_run",default=None)

def schema(c):
    c.execute("""CREATE TABLE IF NOT EXISTS ui_memory_meta(
        id TEXT PRIMARY KEY,uses INTEGER NOT NULL DEFAULT 0,last_used TEXT,
        disposition TEXT NOT NULL DEFAULT 'active',merged_into TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS ui_memory_origins(
        id TEXT PRIMARY KEY,memory_id TEXT NOT NULL,stamp TEXT NOT NULL,
        action TEXT NOT NULL,run_id TEXT,source TEXT NOT NULL)""")

def row(c,rid):
    r=c.execute("SELECT * FROM memories WHERE id=?",(rid,)).fetchone()
    if not r:raise HTTPException(404,"Memory not found")
    return dict(r)

def history(c,item,action,source):
    c.execute("INSERT INTO change_history(id,entity_type,entity_id,version,action,snapshot,source,created_at) VALUES(?,?,?,?,?,?,?,?)",
              (str(uuid4()),"memories",item["id"],item["version"],action,json.dumps(item,ensure_ascii=False),source,now()))
    c.execute("INSERT INTO ui_memory_origins VALUES(?,?,?,?,?,?)",
              (str(uuid4()),item["id"],now(),action,RUN.get(),source))

def clean(s,n):
    if not isinstance(s,str) or not s.strip() or len(s)>n:raise HTTPException(422,"Memory field is empty or too long")
    return s.strip()

def save(key,value,source="user",confidence=1.0):
    key=clean(key,200);value=clean(value,4000)
    if not 0<=confidence<=1:raise HTTPException(422,"Invalid confidence")
    with database(write=True) as c:
        schema(c)
        prior=c.execute("SELECT * FROM memories WHERE deleted_at IS NULL AND lower(key)=lower(?) AND value=? ORDER BY created_at LIMIT 1",(key,value)).fetchone()
        if prior:
            item=dict(prior)
            c.execute("INSERT INTO ui_memory_origins VALUES(?,?,?,?,?,?)",(str(uuid4()),item["id"],now(),"reconfirmed",RUN.get(),source))
            return item
        rid=str(uuid4());stamp=now()
        c.execute("INSERT INTO memories(id,key,value,source,confidence,created_at,updated_at,version,deleted_at) VALUES(?,?,?,?,?,?,?,1,NULL)",(rid,key,value,source,confidence,stamp,stamp))
        item=row(c,rid);history(c,item,"create",source);return item

def list_memory(q="",view="active"):
    with database() as c:
        schema(c)
        rows=[dict(r) for r in c.execute("""SELECT m.*,COALESCE(x.uses,0) AS uses,x.last_used,
            COALESCE(x.disposition,CASE WHEN m.deleted_at IS NULL THEN 'active' ELSE 'dropped' END) disposition,x.merged_into
            FROM memories m LEFT JOIN ui_memory_meta x ON x.id=m.id ORDER BY m.updated_at DESC,m.id""")]
        counts={}
        for r in rows:
            if not r["deleted_at"]:counts.setdefault(r["key"].casefold(),set()).add(r["value"])
        result=[]
        for r in rows:
            if (view=="active") != (r["deleted_at"] is None):continue
            if q.casefold() not in (r["key"]+" "+r["value"]).casefold():continue
            r["conflict"]=len(counts.get(r["key"].casefold(),set()))>1
            result.append(r)
        return result[:200]

def provenance(rid):
    with database() as c:
        schema(c);item=row(c,rid)
        origins=[dict(r) for r in c.execute("SELECT * FROM ui_memory_origins WHERE memory_id=? ORDER BY stamp,id",(rid,))]
        old=[dict(r) for r in c.execute("SELECT version,action,source,created_at FROM change_history WHERE entity_type='memories' AND entity_id=? ORDER BY version",(rid,))]
        return {"memory":item,"origins":origins,"history":old}

def edit(rid,version,key,value):
    key=clean(key,200);value=clean(value,4000)
    with database(write=True) as c:
        schema(c);item=row(c,rid)
        if item["deleted_at"] or item["version"]!=version:raise HTTPException(409,"Memory changed; refresh")
        c.execute("UPDATE memories SET key=?,value=?,updated_at=?,version=version+1 WHERE id=?",(key,value,now(),rid))
        item=row(c,rid);history(c,item,"update","user");return item

def drop(c,rid,version,merged_into=None):
    item=row(c,rid)
    if item["deleted_at"] or item["version"]!=version:raise HTTPException(409,"Memory changed; refresh")
    stamp=now()
    c.execute("UPDATE memories SET deleted_at=?,updated_at=?,version=version+1 WHERE id=?",(stamp,stamp,rid))
    c.execute("""INSERT INTO ui_memory_meta(id,disposition,merged_into) VALUES(?,?,?)
      ON CONFLICT(id) DO UPDATE SET disposition=excluded.disposition,merged_into=excluded.merged_into""",
      (rid,"merged" if merged_into else "dropped",merged_into))
    item=row(c,rid);history(c,item,"merge" if merged_into else "delete","user");return item

def delete(rid,version):
    with database(write=True) as c:
        schema(c);return drop(c,rid,version)

def merge(keep,keep_version,other,other_version,value):
    if keep==other:raise HTTPException(422,"Select two different memories")
    value=clean(value,4000)
    with database(write=True) as c:
        schema(c);a=row(c,keep);b=row(c,other)
        if a["deleted_at"] or b["deleted_at"] or a["version"]!=keep_version or b["version"]!=other_version:raise HTTPException(409,"Memory changed; refresh")
        if a["key"].casefold()!=b["key"].casefold():raise HTTPException(422,"Merge only matching keys")
        c.execute("UPDATE memories SET value=?,updated_at=?,version=version+1 WHERE id=?",(value,now(),keep))
        drop(c,other,other_version,keep)
        item=row(c,keep);history(c,item,"merge_keep","user");return item

def recall(query="",limit=20):
    query=str(query).casefold()
    with database(write=True) as c:
        schema(c)
        rows=[dict(r) for r in c.execute("SELECT * FROM memories WHERE deleted_at IS NULL ORDER BY updated_at DESC,id")]
        conflicts={}
        for r in rows:conflicts.setdefault(r["key"].casefold(),set()).add(r["value"])
        result=[]
        for r in rows:
            if query not in (r["key"]+" "+r["value"]).casefold():continue
            r["conflict"]=len(conflicts[r["key"].casefold()])>1
            result.append(r)
            c.execute("""INSERT INTO ui_memory_meta(id,uses,last_used) VALUES(?,1,?)
                ON CONFLICT(id) DO UPDATE SET uses=uses+1,last_used=excluded.last_used""",(r["id"],now()))
            c.execute("INSERT INTO ui_memory_origins VALUES(?,?,?,?,?,?)",(str(uuid4()),r["id"],now(),"retrieved",RUN.get(),"agent"))
            if len(result)>=max(1,min(limit,50)):break
        return result

def context_messages(messages):
    """Do not resend old turns containing memory tool results to the provider.
    Current turn remains intact so the graph can complete tool protocol.
    Other historical human/assistant messages are still ordinary conversation history.
    """
    names={"remember_preference","recall_preferences","find_preference"}
    turns=[];current=[]
    for msg in messages:
        if getattr(msg,"type",None)=="human" and current:
            turns.append(current);current=[]
        current.append(msg)
    result=[]
    for turn in turns:
        if any(getattr(msg,"name",None) in names or any(call.get("name") in names for call in getattr(msg,"tool_calls",[])) for msg in turn):continue
        result.extend(turn)
    return result+current
