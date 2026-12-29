from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,Field
from app.operations import ui_routing as r,ui_workflows as w,ui_triggers as t,supervisor,policy
router=APIRouter(prefix="/api/ui/automation",tags=["Routing and workflows"])

class RouteInput(BaseModel):
    message:str=Field(min_length=1,max_length=4000)
    assistant:str|None=None
class Plugin(BaseModel):
    name:str
    folder:str=Field(min_length=1,max_length=1000)
    enabled:bool=False
class Switch(BaseModel):
    enabled:bool
class Save(BaseModel):
    spec:w.Spec
    expected:int|None=None
class Restore(BaseModel):
    version:int=Field(ge=1)
    expected:int=Field(ge=1)
class Start(BaseModel):
    version:int=Field(ge=1)
    inputs:dict=Field(default_factory=dict)
    dry_run:bool=True
    key:str=Field(min_length=1,max_length=150)
class Inbox(BaseModel):
    target:str=Field(min_length=1,max_length=100)
    item_id:str=Field(min_length=1,max_length=200)

def safe(fn,*args):
    try:return fn(*args)
    except ValueError as e:raise HTTPException(422,str(e)) from e
    except LookupError as e:raise HTTPException(404,str(e)) from e

@router.post("/route")
def route(body:RouteInput):return safe(r.explain,body.message,body.assistant)
@router.get("/permissions")
def permissions():return r.inventory()
@router.post("/plugins")
def plugin(body:Plugin):return safe(r.save_plugin,body.name,body.folder,body.enabled)
@router.put("/tools/{tool}")
def tool(tool:str,body:Switch):return safe(r.switch,tool,body.enabled)
@router.get("/workflows")
def workflows():return w.listing()
@router.post("/validate")
def validate(body:w.Spec):return {"errors":w.check(body)}
@router.post("/workflows")
def create(body:Save):return w.save(body.spec)
@router.get("/workflows/{wid}")
def read(wid:str,version:int|None=None):return w.version(wid,version)
@router.put("/workflows/{wid}")
def update(wid:str,body:Save):
    if body.expected is None:raise HTTPException(422,"Expected version required")
    return w.save(body.spec,wid,body.expected)
@router.get("/workflows/{wid}/versions")
def versions(wid:str):return w.versions(wid)
@router.post("/workflows/{wid}/restore")
def restore(wid:str,body:Restore):return w.restore(wid,body.version,body.expected)
@router.post("/workflows/{wid}/run")
def start(wid:str,body:Start):return w.run(wid,body.version,body.inputs,body.dry_run,body.key)
@router.get("/runs")
def history(workflow_id:str|None=None):return w.history(workflow_id)
@router.post("/runs/{rid}/resume")
def resume(rid:str):return w.advance(rid)
@router.get("/runs/{rid}/approvals")
def approvals(rid:str):return policy.approvals(rid)
@router.get("/triggers")
def triggers():return t.listing()
@router.post("/triggers")
def trigger(body:t.Trigger):return safe(t.save,body)
@router.put("/triggers/{tid}")
def toggle(tid:str,body:Switch):return safe(t.toggle,tid,body.enabled)
@router.post("/inbox")
def inbox(body:Inbox):return t.inbox(body.target,body.item_id)

class Compensation(BaseModel):
    confirmation:str

@router.post("/runs/{rid}/compensate")
def compensate(rid:str,body:Compensation):return w.compensate(rid,body.confirmation)
