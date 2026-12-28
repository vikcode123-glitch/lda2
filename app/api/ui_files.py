"""Permission-aware file browser. Shares the previous workspace permission file."""
import hashlib
import json
import os
import threading
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

router=APIRouter(prefix="/api/ui/files",tags=["UI files"])
LOCK=threading.RLock()
# The existing dependency reads workspace_permissions.json. Refuse ambiguous legacy config.
PERMISSIONS_FILE=Path("workspace_permissions.json")


def read_rules():
    if not PERMISSIONS_FILE.is_file():
        raise HTTPException(503,"workspace_permissions.json is missing; check the existing workspace configuration")
    try:
        raw=json.loads(PERMISSIONS_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw,dict):raise ValueError()
        rules={}
        for root,actions in raw.items():
            if not isinstance(actions,list) or any(a not in ("read","write") for a in actions):raise ValueError()
            rules[Path(root).resolve()]=set(actions)
        return rules
    except (ValueError,OSError,RuntimeError):
        raise HTTPException(500,"Workspace permission configuration is invalid")


def target(path):
    try:return Path(path).resolve()
    except (ValueError,OSError,RuntimeError):raise HTTPException(400,"Invalid path")


def permissions(path,rules):
    possible=[(root,actions) for root,actions in rules.items() if path.is_relative_to(root)]
    return max(possible,key=lambda p:len(p[0].parts))[1] if possible else set()


def allowed(path,rules,action="read"):
    p=target(path)
    if action not in permissions(p,rules):raise HTTPException(403,"This path is outside the allowed folder permissions")
    return p


def write_rules(rules):
    payload=json.dumps({str(k):sorted(v) for k,v in rules.items()},indent=2)
    temp=None
    try:
        with NamedTemporaryFile(mode="w",encoding="utf-8",dir=PERMISSIONS_FILE.resolve().parent,delete=False) as f:
            temp=f.name;f.write(payload)
        os.replace(temp,PERMISSIONS_FILE)
    finally:
        if temp and os.path.exists(temp):os.unlink(temp)


class FolderRule(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str=Field(min_length=1,max_length=1000)
    write:bool=False


@router.get("/folders")
def folders():
    with LOCK:
        return [{"path":str(p),"read":("read" in a),"write":("write" in a)} for p,a in read_rules().items()]


@router.post("/folders")
def add_folder(data:FolderRule):
    with LOCK:
        rules=read_rules();p=target(data.path)
        if not p.is_dir():raise HTTPException(422,"Folder must already exist")
        if p==p.parent:raise HTTPException(422,"Grant a specific folder, not an entire drive")
        # User may only extend the existing workspace tree in this fast-track edition.
        workspace=Path("workspace").resolve()
        if not p.is_relative_to(workspace):
            raise HTTPException(403,"New grants are restricted to the project workspace folder")
        rules[p]={"read","write"} if data.write else {"read"}
        write_rules(rules)
        return {"path":str(p),"read":True,"write":data.write}


@router.delete("/folders")
def remove_folder(path:str):
    with LOCK:
        rules=read_rules();p=target(path)
        if p not in rules:raise HTTPException(404,"Folder rule not found")
        # Explicit deny prevents inherited read from a broader root or nested grants.
        for root in list(rules):
            if root.is_relative_to(p):del rules[root]
        rules[p]=set()
        write_rules(rules)
        return {"path":str(p),"read":False,"write":False}


@router.get("/browse")
def browse(path:str=Query(...,min_length=1)):
    with LOCK:
        rules=read_rules();p=allowed(path,rules)
        if not p.is_dir():raise HTTPException(404,"Folder not found")
        items=[]
        try:
            for item in p.iterdir():
                if item.is_symlink():continue
                child=target(item)
                if "read" not in permissions(child,rules):continue
                try:
                    stat=child.stat()
                    if not child.is_dir() and not child.is_file():continue
                    items.append({"name":item.name,"path":str(child),"directory":child.is_dir(),"size":None if child.is_dir() else stat.st_size,"modified":stat.st_mtime,"write":"write" in permissions(child,rules)})
                except OSError:continue
        except OSError:raise HTTPException(403,"Folder could not be read")
        items.sort(key=lambda i:(not i["directory"],i["name"].casefold()))
        parent=str(p.parent) if "read" in permissions(p.parent,rules) else None
        return {"path":str(p),"parent":parent,"items":items,"write":"write" in permissions(p,rules)}


@router.get("/read")
def read_file(path:str):
    with LOCK:
        rules=read_rules();p=allowed(path,rules)
        if not p.is_file():raise HTTPException(404,"File not found")
        if p.stat().st_size>1_000_000:raise HTTPException(413,"Preview limit is 1 MB")
        try:
            raw=p.read_bytes()
            if len(raw)>1_000_000:raise HTTPException(413,"Preview limit is 1 MB")
            content=raw.decode("utf-8")
        except UnicodeError:raise HTTPException(415,"This file is not UTF-8 text; preview unavailable")
        except OSError:raise HTTPException(403,"File could not be read")
        return {"path":str(p),"content":content,"write":"write" in permissions(p,rules),"etag":hashlib.sha256(raw).hexdigest()}

class FileEdit(BaseModel):
    model_config=ConfigDict(extra="forbid")
    path:str
    content:str
    etag:str=Field(min_length=64,max_length=64)


@router.post("/write")
def write_file(data:FileEdit):
    content=data.content.encode("utf-8")
    if len(content)>1_000_000:raise HTTPException(413,"File limit is 1 MB")
    with LOCK:
        rules=read_rules();p=allowed(data.path,rules,"write")
        if not p.is_file():raise HTTPException(404,"File not found")
        try:
            if p.stat().st_size>1_000_000:raise HTTPException(413,"File limit is 1 MB")
            actual=hashlib.sha256(p.read_bytes()).hexdigest()
            if actual!=data.etag:raise HTTPException(409,"File changed elsewhere; reload before saving")
            temp=None
            try:
                with NamedTemporaryFile(mode="wb",dir=p.parent,delete=False) as f:
                    temp=f.name;f.write(content)
                # Recheck permission and version before replacing.
                if allowed(data.path,read_rules(),"write")!=p or hashlib.sha256(p.read_bytes()).hexdigest()!=actual:
                    raise HTTPException(409,"File or permissions changed")
                os.replace(temp,p)
            finally:
                if temp and os.path.exists(temp):os.unlink(temp)
        except OSError:raise HTTPException(403,"File could not be saved")
        return {"path":str(p),"etag":hashlib.sha256(content).hexdigest()}
