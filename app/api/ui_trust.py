from fastapi import APIRouter,Query
from pydantic import BaseModel,Field
from app.operations import ui_safety as s,ui_data as d,store,policy

router=APIRouter(prefix="/api/ui/trust",tags=["Safety and privacy"])

class SaveRules(BaseModel):
    rules:s.Rules
    etag:str=Field(min_length=64,max_length=64)

class TestRule(BaseModel):
    rules:s.Rules
    actor:str=Field(min_length=1,max_length=100)
    tool:str=Field(min_length=1,max_length=100)
    args:dict=Field(default_factory=dict)

class Reveal(BaseModel):
    thread_id:str=Field(max_length=100)
    token:str=Field(max_length=100)
    confirmation:str

class ErasePlan(BaseModel):
    confirmation:str
    acknowledged:bool=False

@router.get("/rules")
def rules():return s.read()
@router.put("/rules")
def save_rules(body:SaveRules):return s.save(body.rules,body.etag)
@router.post("/rules/test")
def test_rule(body:TestRule):return s.test_action(body.rules.model_dump(),body.actor,body.tool,body.args)
@router.get("/previews/{rid}")
def previews(rid:str):return s.previews(rid)
@router.get("/approvals")
def approvals():return {"server_time":store.now(),"items":policy.approvals()}
@router.get("/audit")
def audit(q:str=Query("",max_length=200),event:str=Query("",max_length=100),offset:int=Query(0,ge=0),limit:int=Query(500,ge=1,le=1000)):
    return s.audit(q,event,offset,limit)
@router.get("/audit/verify")
def verify():return store.verify_audit()
@router.get("/outbound")
def outbound():return s.outbound_list()
@router.get("/redactions")
def redactions():return s.redactions()
@router.post("/redactions/reveal")
def reveal(body:Reveal):return s.reveal(body.thread_id,body.token,body.confirmation)
@router.get("/data")
def data():return {"files":d.inventory()}
@router.get("/export")
def export():return d.export_data()
@router.post("/erase-plan")
def erase_plan(body:ErasePlan):return d.prepare(body.confirmation,body.acknowledged)
