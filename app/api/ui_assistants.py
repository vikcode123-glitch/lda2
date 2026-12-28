from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,Field
from app.operations import ui_artifacts as a,ui_runs as r,ui_memory as m,store

router=APIRouter(prefix="/api/ui",tags=["Assistants, runs and memory"])

class Generate(BaseModel):
    kind:Literal["meeting","presentation","email"]
    text:str=Field(default="",max_length=4000)
    source_path:str|None=Field(default=None,max_length=4096)
    consent:bool=False

class Draft(BaseModel):
    payload:dict

class Replay(BaseModel):
    prompt:str|None=Field(default=None,min_length=1,max_length=4000)
    consent:bool=False

class Prefer(BaseModel):
    chosen:str

class MemoryData(BaseModel):
    key:str=Field(min_length=1,max_length=200)
    value:str=Field(min_length=1,max_length=4000)

class MemoryEdit(MemoryData):
    version:int=Field(ge=1)

class Merge(BaseModel):
    keep:str
    other:str
    keep_version:int=Field(ge=1)
    other_version:int=Field(ge=1)
    value:str=Field(min_length=1,max_length=4000)

@router.get("/artifacts")
def artifacts(kind:Literal["meeting","presentation","email"]):return a.listing(kind)
@router.post("/artifacts",status_code=201)
def generate(body:Generate):
    if not body.consent:raise HTTPException(422,"Confirm cloud model use before generation")
    return a.generate(body.kind,body.text,body.source_path)
@router.get("/artifacts/{rid}")
def artifact(rid:str):return a.get(rid)
@router.put("/artifacts/{rid}")
def edit_artifact(rid:str,body:Draft):return a.update(rid,body.payload)
@router.get("/artifacts/{rid}/html")
def presentation(rid:str):
    item=a.get(rid)
    if item["kind"]!="presentation":raise HTTPException(422,"Not a presentation")
    # JSON response, never active HTML from an authenticated API origin.
    return {"html":a.presentation_html(item["payload"])}
@router.post("/artifacts/{rid}/tasks/{position}")
def meeting_task(rid:str,position:int):return a.task(rid,position)

@router.get("/run-history")
def runs():return store.list_runs(200)
@router.get("/run-history/{rid}")
def details(rid:str):return r.details(rid)
@router.post("/run-history/{rid}/replay")
def replay(rid:str,body:Replay):
    if not body.consent:raise HTTPException(422,"Confirm model use")
    return r.replay(rid,body.prompt)
@router.post("/run-history/{rid}/resume")
def resume(rid:str):return r.resume(rid)
@router.post("/run-history/{rid}/prefer")
def prefer(rid:str,body:Prefer):return r.prefer(rid,body.chosen)
@router.get("/run-compare")
def compare(a:str,b:str):return r.compare(a,b)

@router.get("/memory")
def memory(q:str=Query("",max_length=200),view:Literal["active","dropped"]="active"):return m.list_memory(q,view)
@router.post("/memory",status_code=201)
def add_memory(body:MemoryData):return m.save(body.key,body.value)
@router.get("/memory/{rid}")
def provenance(rid:str):return m.provenance(rid)
@router.patch("/memory/{rid}")
def edit_memory(rid:str,body:MemoryEdit):return m.edit(rid,body.version,body.key,body.value)
@router.delete("/memory/{rid}")
def delete_memory(rid:str,version:int=Query(...,ge=1)):return m.delete(rid,version)
@router.post("/memory/merge")
def merge_memory(body:Merge):return m.merge(body.keep,body.keep_version,body.other,body.other_version,body.value)
