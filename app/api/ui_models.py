from fastapi import APIRouter, HTTPException
from pydantic import BaseModel,Field
from app.operations import model_runtime as m
router=APIRouter(prefix="/api/ui",tags=["Models and usage"])

def call(fn,*args):
    try:return fn(*args)
    except LookupError as e:raise HTTPException(404,str(e)) from e
    except ValueError as e:raise HTTPException(422,str(e)) from e

class Selection(BaseModel):
    primary:str=Field(max_length=100)
    fallbacks:list[str]=Field(default_factory=list,max_length=4)

@router.get("/models")
def models():return m.catalog()

@router.post("/models",status_code=201)
def add(data:m.ModelSpec):return {"id":call(m.add,data)}

@router.post("/models/{mid}/test")
def test(mid:str):
    from app.llm.gateway import get_model
    return call(m.probe,mid,get_model)

@router.put("/models/selection")
def select(data:Selection):return call(m.select,data.primary,data.fallbacks)

@router.get("/model-usage")
def usage():return m.report()

@router.get("/runs/{run_id}/details")
def run_details(run_id:str):
    from app.operations import store
    run=call(store.get_run,run_id)
    return {**m.report(run_id),"routing":run["detail"].get("routing")}
