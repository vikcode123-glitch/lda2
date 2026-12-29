from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from app.operations import ui_monitoring as monitor
from typing import Literal

router=APIRouter(prefix="/api/ui/monitoring",tags=["UI monitoring"])

@router.get("/runs")
def runs(q:str=Query("",pattern=r"^[0-9a-f-]*$",max_length=36),limit:int=Query(50,ge=1,le=100)):
    return monitor.runs(q,limit)

@router.get("/usage")
def usage():
    return monitor.usage_history()

@router.get("/quality")
def quality():
    return monitor.quality_history()

@router.post("/quality/routing")
def evaluate():
    return monitor.evaluate_routing()

@router.get("/health")
def health():
    return monitor.health()

class Consent(BaseModel):
    model_config=ConfigDict(extra="forbid")
    enabled:bool

@router.get("/diagnostics")
def diagnostics():
    return monitor.diagnostic_settings()

@router.put("/diagnostics")
def consent(body:Consent):
    return monitor.set_diagnostics(body.enabled)

class Diagnostic(BaseModel):
    model_config=ConfigDict(extra="forbid")
    source:Literal["browser_error"]

@router.post("/diagnostics")
def report(body:Diagnostic):
    return {"recorded":monitor.record_diagnostic(body.source)}

@router.delete("/diagnostics")
def clear():
    monitor.clear_diagnostics()
    return monitor.diagnostic_settings()
