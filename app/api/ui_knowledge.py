from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from app.knowledge import secure_index as idx, answers

router=APIRouter(prefix="/api/ui/knowledge",tags=["Knowledge"])
legacy_router=APIRouter(prefix="/knowledge",tags=["Knowledge compatibility"])

class IndexRequest(BaseModel):
    folder:str=Field(min_length=1,max_length=4096)
class AskRequest(BaseModel):
    question:str=Field(min_length=1,max_length=4000)
    use_model:bool=False
class Judgment(BaseModel):
    a:str=Field(max_length=64)
    b:str=Field(max_length=64)
    choice:str=Field(max_length=64)
class Question(BaseModel):
    question:str=Field(min_length=1,max_length=4000)
    expected_path:str=Field(min_length=1,max_length=4096)

@router.get("/status")
def status():return idx.stats()
@router.post("/index",status_code=202)
def index(body:IndexRequest):return idx.start(body.folder)
@router.get("/jobs/{jid}")
def job(jid:str):return idx.job(jid)
@router.post("/jobs/{jid}/cancel")
def cancel(jid:str):return idx.cancel(jid)
@router.post("/jobs/{jid}/retry",status_code=202)
def retry(jid:str):
    j=idx.job(jid)
    if not j["root"]:raise HTTPException(403,"Folder access revoked")
    return idx.start(j["root"])
@router.post("/purge")
def purge():return {"removed":idx.purge()}
@router.post("/ask")
def ask(body:AskRequest):return answers.answer(body.question,body.use_model)
@router.get("/sources/{pid}")
def source(pid:str):return idx.source(pid)
@router.post("/judgment")
def judgment(body:Judgment):return answers.judge(body.a,body.b,body.choice)
@router.get("/questions")
def questions():return answers.questions()
@router.post("/questions",status_code=201)
def add_question(body:Question):return answers.add_question(body.question,body.expected_path)
@router.delete("/questions/{qid}")
def delete_question(qid:str):return answers.delete_question(qid)
@router.post("/evaluations")
def evaluate():return answers.evaluate()
@router.get("/evaluations")
def evaluations():return answers.evaluations()

@legacy_router.get("/stats")
def legacy_stats():return idx.stats()
@legacy_router.post("/refresh",status_code=202)
def legacy_refresh():return idx.start()
@legacy_router.get("/search")
def legacy_search(query:str=Query(...,min_length=1,max_length=4000),k:int=Query(5,ge=1,le=8)):return idx.retrieve(query,k)
