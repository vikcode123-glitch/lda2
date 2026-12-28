"""Local incremental, permission-gated passage index (SQLite FTS5 / BM25)."""
import hashlib
import io
import json
import os
import re
import sqlite3
import threading
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException
from app.api import ui_files
from app.core.config import config

MAX_BYTES=20*1024*1024
MAX_TEXT=200_000
MAX_FILES=500
MAX_ENTRIES=10_000
EXT={".txt",".md",".csv",".json",".pdf",".xlsx",".docx"}
LOCK=threading.RLock()
SCHEMA="""
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents(path TEXT PRIMARY KEY,digest TEXT NOT NULL,mtime REAL NOT NULL,size INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS passages(id TEXT PRIMARY KEY,path TEXT NOT NULL,location TEXT NOT NULL,body TEXT NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(id UNINDEXED,body, tokenize='unicode61');
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,root TEXT NOT NULL,status TEXT NOT NULL,total INTEGER NOT NULL DEFAULT 0,done INTEGER NOT NULL DEFAULT 0,message TEXT NOT NULL DEFAULT '',created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS job_files(job_id TEXT NOT NULL,path TEXT NOT NULL,status TEXT NOT NULL,message TEXT NOT NULL DEFAULT '',PRIMARY KEY(job_id,path));
CREATE TABLE IF NOT EXISTS judgments(a TEXT NOT NULL,b TEXT NOT NULL,choice TEXT NOT NULL,PRIMARY KEY(a,b));
CREATE TABLE IF NOT EXISTS questions(id TEXT PRIMARY KEY,question TEXT NOT NULL,expected_path TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS evaluations(id TEXT PRIMARY KEY,stamp REAL NOT NULL,total INTEGER NOT NULL,hits INTEGER NOT NULL,mrr REAL NOT NULL,details TEXT NOT NULL);
"""
@contextmanager
def db():
    p=config.settings.data_dir/"ui_knowledge.db"
    p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(p,timeout=10)
    c.row_factory=sqlite3.Row
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        yield c
        c.commit()
    except Exception:
        c.rollback();raise
    finally:c.close()

def digest(raw):return hashlib.sha256(raw).hexdigest()
def root_path(c):
    r=c.execute("SELECT value FROM settings WHERE key='root'").fetchone()
    return Path(r[0]) if r else None

def verified(path,root,rules):
    p=Path(path)
    resolved=ui_files.allowed(str(p),rules)
    if resolved!=p or not root or "read" not in ui_files.permissions(root,rules) or not resolved.is_relative_to(root):
        raise HTTPException(403,"Source is outside the selected and allowed folder")
    # Exclude symlink components and secret/hidden files even if a broad folder was granted.
    if any(x.startswith(".") for x in resolved.relative_to(root).parts) or any(x.is_symlink() for x in [p,*p.parents]):
        raise HTTPException(403,"Hidden or linked sources are not indexed")
    if not resolved.is_file() or resolved.suffix.lower() not in EXT:
        raise HTTPException(404,"Source file unavailable")
    return resolved

def raw_file(p):
    if p.stat().st_size>MAX_BYTES:raise ValueError("File exceeds 20 MiB")
    with p.open("rb") as f:data=f.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:raise ValueError("File exceeds 20 MiB")
    return data

def archive_check(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)>3000 or sum(i.file_size for i in infos)>100*1024*1024:
            raise ValueError("Office archive expansion limit exceeded")

def extract(p,raw):
    ext=p.suffix.lower()
    if ext in {".txt",".md",".csv",".json"}:
        yield ("Text",raw.decode("utf-8-sig"))
    elif ext==".pdf":
        try:from pypdf import PdfReader
        except ImportError:raise ValueError("Install pypdf to index PDF files")
        reader=PdfReader(io.BytesIO(raw))
        if reader.is_encrypted:raise ValueError("Encrypted PDF unsupported")
        if len(reader.pages)>100:raise ValueError("PDF exceeds 100-page limit")
        for i,page in enumerate(reader.pages,1):yield (f"Page {i}",page.extract_text() or "")
    elif ext==".docx":
        archive_check(raw)
        try:from docx import Document
        except ImportError:raise ValueError("Install python-docx to index DOCX files")
        doc=Document(io.BytesIO(raw))
        yield ("Paragraphs","\n".join(x.text for x in doc.paragraphs))
        for i,t in enumerate(doc.tables,1):
            yield (f"Table {i}","\n".join(" | ".join(cell.text for cell in row.cells) for row in t.rows))
    elif ext==".xlsx":
        archive_check(raw)
        try:from openpyxl import load_workbook
        except ImportError:raise ValueError("Install openpyxl to index XLSX files")
        book=load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
        try:
            for sheet in book.worksheets:
                if (sheet.max_row or 0)>5000 or (sheet.max_column or 0)>100:raise ValueError("Sheet row/column limit exceeded")
                rows=[]
                for i,row in enumerate(sheet.iter_rows(max_row=min(sheet.max_row or 5000,5000),max_col=min(sheet.max_column or 100,100),values_only=True),1):
                    if any(x is not None for x in row):rows.append(f"Row {i}: "+" | ".join(str(x) if x is not None else "" for x in row))
                yield ("Sheet "+sheet.title,"\n".join(rows))
        finally:book.close()

def chunks(p,raw):
    result=[];total=0
    for loc,text in extract(p,raw):
        total+=len(text)
        if total>MAX_TEXT:raise ValueError("Extracted text exceeds 200,000 characters")
        text=text.strip()
        start=0
        while start<len(text):
            end=min(start+1200,len(text))
            if end<len(text):
                split=max(text.rfind("\n",start+600,end),text.rfind(" ",start+600,end))
                if split>start:end=split
            body=text[start:end].strip()
            if body:result.append((loc+f" · chars {start+1}–{end}",body))
            if end==len(text):break
            start=max(start+1,end-150)
    if not result:raise ValueError("No extractable text (scanned PDF may need OCR)")
    return result

def delete_doc(c,path):
    c.execute("DELETE FROM fts WHERE id IN (SELECT id FROM passages WHERE path=?)",(path,))
    c.execute("DELETE FROM passages WHERE path=?",(path,))
    c.execute("DELETE FROM documents WHERE path=?",(path,))

def discover(root):
    count=0;found=[];rules=ui_files.read_rules()
    for folder,dirs,files in os.walk(root,followlinks=False,onerror=lambda e: (_ for _ in ()).throw(e)):
        count+=len(dirs)+len(files)
        if count>MAX_ENTRIES:raise ValueError("Folder exceeds scan limit; choose a smaller folder")
        dirs[:]=[d for d in dirs if not d.startswith(".") and not (Path(folder)/d).is_symlink() and "read" in ui_files.permissions((Path(folder)/d).resolve(),rules)]
        for name in files:
            p=Path(folder)/name
            if p.suffix.lower() not in EXT:continue
            try:found.append(verified(p,root,rules))
            except HTTPException:continue
            if len(found)>MAX_FILES:raise ValueError("More than 500 supported files; choose a smaller folder")
    return sorted(set(found))

def recover():
    with db() as c:c.execute("UPDATE jobs SET status='interrupted',message='Server restarted; retry to resume incrementally' WHERE status IN ('running','cancelling')")

def start(folder=None,background=True):
    with LOCK,ui_files.LOCK:
        with db() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM jobs WHERE status IN ('running','cancelling')").fetchone():raise HTTPException(409,"Indexing already running")
            previous=root_path(c)
            root=ui_files.allowed(folder or str(previous or Path('workspace/knowledge').resolve()),ui_files.read_rules())
            if not root.is_dir():raise HTTPException(422,"Choose an existing readable folder")
            if previous!=root:
                c.execute("DELETE FROM fts")
                c.execute("DELETE FROM passages")
                c.execute("DELETE FROM documents")
                c.execute("INSERT OR REPLACE INTO settings VALUES('root',?)",(str(root),))
            jid=str(uuid4())
            c.execute("INSERT INTO jobs(id,root,status,created) VALUES(?,?,'running',?)",(jid,str(root),time.time()))
        if background:threading.Thread(target=run,args=(jid,root),daemon=True,name="lumi-index").start()
    if not background:run(jid,root)
    return job(jid)

def cancelled(c,jid):
    return c.execute("SELECT status FROM jobs WHERE id=?",(jid,)).fetchone()[0]!="running"

def finish(jid,status,message=""):
    with db() as c:
        c.execute("UPDATE jobs SET status=CASE WHEN status='cancelling' THEN 'cancelled' ELSE ? END,message=? WHERE id=?",(status,message,jid))

def run(jid,root):
    try:
        with ui_files.LOCK:
            ui_files.allowed(str(root),ui_files.read_rules())
            files=discover(root)
        with db() as c:
            c.execute("UPDATE jobs SET total=? WHERE id=?",(len(files),jid))
        for p in files:
            with db() as c:
                if cancelled(c,jid):finish(jid,"cancelled");return
            status="failed";message=""
            try:
                with ui_files.LOCK:
                    verified(p,root,ui_files.read_rules());raw=raw_file(p);stat=p.stat()
                h=digest(raw)
                with db() as c:previous=c.execute("SELECT digest FROM documents WHERE path=?",(str(p),)).fetchone()
                unchanged=previous is not None and previous[0]==h
                parts=[] if unchanged else chunks(p,raw)
                with ui_files.LOCK,db() as c:
                    c.execute("BEGIN IMMEDIATE")
                    if cancelled(c,jid):break
                    verified(p,root,ui_files.read_rules())
                    if digest(raw_file(p))!=h:raise ValueError("File changed during indexing; retry")
                    if unchanged:
                        c.execute("UPDATE documents SET mtime=?,size=? WHERE path=?",(stat.st_mtime,len(raw),str(p)))
                        status="unchanged"
                    else:
                        delete_doc(c,str(p))
                        c.execute("INSERT INTO documents VALUES(?,?,?,?)",(str(p),h,stat.st_mtime,len(raw)))
                        for i,(loc,body) in enumerate(parts):
                            pid=digest((str(p)+":"+h+":"+str(i)).encode())
                            c.execute("INSERT INTO passages VALUES(?,?,?,?)",(pid,str(p),loc,body))
                            c.execute("INSERT INTO fts VALUES(?,?)",(pid,body))
                        status="changed"
                    c.execute("INSERT INTO job_files VALUES(?,?,?,?)",(jid,str(p),status,message))
                    c.execute("UPDATE jobs SET done=done+1 WHERE id=?",(jid,))
            except Exception as exc:
                message=exc.detail if isinstance(exc,HTTPException) else str(exc) if isinstance(exc,ValueError) and not isinstance(exc,UnicodeError) else type(exc).__name__
                # Failed reparses must never leave old passages retrievable.
                with db() as c:
                    c.execute("BEGIN IMMEDIATE")
                    delete_doc(c,str(p))
                    c.execute("INSERT OR REPLACE INTO job_files VALUES(?,?,?,?)",(jid,str(p),"failed",str(message)[:200]))
                    c.execute("UPDATE jobs SET done=done+1 WHERE id=?",(jid,))
        with ui_files.LOCK,db() as c:
            c.execute("BEGIN IMMEDIATE")
            if cancelled(c,jid):
                c.execute("UPDATE jobs SET status='cancelled' WHERE id=?",(jid,));return
            keep={str(p) for p in files}
            for r in c.execute("SELECT path FROM documents").fetchall():
                if r[0] not in keep:
                    delete_doc(c,r[0])
                    c.execute("INSERT OR IGNORE INTO job_files VALUES(?,?,?,?)",(jid,r[0],"removed","No longer within the readable scan"))
            c.execute("UPDATE jobs SET status='completed' WHERE id=?",(jid,))
    except Exception as exc:
        finish(jid,"failed",str(exc)[:200] if isinstance(exc,ValueError) else type(exc).__name__)

def cancel(jid):
    with db() as c:
        changed=c.execute("UPDATE jobs SET status='cancelling' WHERE id=? AND status='running'",(jid,)).rowcount
        if not changed:raise HTTPException(409,"Indexing job is not running")
    return job(jid)

def job(jid):
    with ui_files.LOCK,db() as c:
        r=c.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
        if not r:raise HTTPException(404,"Index job not found")
        rules=ui_files.read_rules()
        result=dict(r)
        allowed_root="read" in ui_files.permissions(Path(r["root"]),rules)
        result["root"]=r["root"] if allowed_root else None
        result["files"]=[dict(x) for x in c.execute("SELECT path,status,message FROM job_files WHERE job_id=? ORDER BY path",(jid,)) if allowed_root and visible(x["path"],Path(r["root"]),rules)]
        return result

def visible(path,root,rules):
    try:
        p=Path(path)
        return bool(root and p.is_relative_to(root) and p.resolve()==p and "read" in ui_files.permissions(p,rules) and not any(x.startswith(".") for x in p.relative_to(root).parts))
    except (OSError,RuntimeError,ValueError):return False

def current(c,root,rules,row,cache):
    path=row["path"]
    if path not in cache:
        try:
            p=verified(path,root,rules)
            cache[path]=digest(raw_file(p))==row["digest"]
        except (HTTPException,OSError,ValueError,RuntimeError):cache[path]=False
    return cache[path]

def stats():
    with ui_files.LOCK,db() as c:
        root=root_path(c);rules=ui_files.read_rules()
        active=root is not None and "read" in ui_files.permissions(root,rules)
        docs=[]
        for r in c.execute("SELECT * FROM documents ORDER BY path"):
            if active and visible(r["path"],root,rules):
                try:
                    st=verified(r["path"],root,rules).stat()
                    fresh=st.st_mtime==r["mtime"] and st.st_size==r["size"]
                except (HTTPException,OSError,RuntimeError):fresh=False
                docs.append({**dict(r),"current":fresh})
        last=c.execute("SELECT id FROM jobs ORDER BY created DESC LIMIT 1").fetchone()
    return {"root":str(root) if active else None,"documents":docs,"count":len(docs),"last_job":job(last[0]) if last else None,"method":"SQLite FTS5 BM25 keyword ranking","semantic":False}

STOP=set("a an the is are was were be to of for on in at do does did how what which where when who why please tell me about and or from with by can could would should it this that correct value".split())
def terms(query):
    return list(dict.fromkeys(x for x in re.findall(r"[^\W_]+",query.casefold()) if x not in STOP and len(x)>1))[:20]

def retrieve(query,k=8):
    words=terms(query)
    if not words:return []
    match=" OR ".join('"'+t+'"' for t in words)
    with ui_files.LOCK,db() as c:
        root=root_path(c);rules=ui_files.read_rules();cache={};results=[];per_path={}
        if not root or "read" not in ui_files.permissions(root,rules):return []
        rows=c.execute("""SELECT p.*,d.digest,d.mtime,bm25(fts) AS score FROM fts
            JOIN passages p ON p.id=fts.id JOIN documents d ON d.path=p.path
            WHERE fts MATCH ? ORDER BY score LIMIT 160""",(match,))
        for r in rows:
            if not current(c,root,rules,r,cache):continue
            if per_path.get(r["path"],0)>=3:continue
            hit=[w for w in words if re.search(r"(?<!\w)"+re.escape(w)+r"(?!\w)",r["body"],re.I)]
            if not hit:continue
            per_path[r["path"]]=per_path.get(r["path"],0)+1
            results.append({**dict(r),"matched_terms":hit,"rank":len(results)+1})
            if len(results)>=k:break
        return results

def source(pid):
    with ui_files.LOCK,db() as c:
        r=c.execute("SELECT p.*,d.digest,d.mtime FROM passages p JOIN documents d ON d.path=p.path WHERE p.id=?",(pid,)).fetchone()
        if not r or not current(c,root_path(c),ui_files.read_rules(),r,{}):raise HTTPException(404,"Source unavailable, changed or permission revoked")
        return dict(r)

def purge():
    # Physically remove cached passages that are no longer readable; current search already fails closed.
    with ui_files.LOCK,db() as c:
        rules=ui_files.read_rules();root=root_path(c);c.execute("BEGIN IMMEDIATE")
        removed=0
        for r in c.execute("SELECT path FROM documents").fetchall():
            try:verified(r[0],root,rules)
            except (HTTPException,OSError,RuntimeError):delete_doc(c,r[0]);removed+=1
        return removed
