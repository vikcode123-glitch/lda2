"""Frontend-facing safety, orchestration and monitoring APIs."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.agents.graph import stream_graph, resume_graph
from app.operations import policy, store, supervisor, workflows

router = APIRouter(prefix="/api", tags=["assistant operations"])


class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    thread_id: str = Field(default="default", pattern=r"^[\w-]{1,100}$")
    dry_run: bool = False
    agent: str | None = Field(default=None, max_length=100)


class Decision(BaseModel):
    approve: bool


class Correction(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    agent: str


class CustomAgent(BaseModel):
    name: str
    description: str = Field(max_length=1000)
    tools: list[str] = Field(max_length=20)


class WorkflowInput(BaseModel):
    inputs: dict = Field(default_factory=dict)


class DraftInput(BaseModel):
    description: str = Field(min_length=1, max_length=4000)


def client_error(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/assistant/chat")
def chat(data: ChatInput):
    return {"events": client_error(
        lambda: list(stream_graph(data.message, data.thread_id, data.dry_run, data.agent))
    )}


@router.post("/assistant/resume/{thread_id}")
def resume(thread_id: str):
    return {"events": client_error(lambda: list(resume_graph(thread_id)))}


@router.get("/approvals")
def get_approvals(run_id: str | None = None, status: str | None = None):
    return policy.approvals(run_id, status)


@router.post("/approvals/{approval_id}/decision")
def approval_decision(approval_id: str, data: Decision):
    return client_error(policy.decide, approval_id, data.approve)


@router.get("/assistants")
def assistants():
    return {name: sorted(tools) for name, tools in supervisor.agent_map().items()}


@router.post("/assistants")
def create_assistant(data: CustomAgent):
    return client_error(supervisor.register_agent, data.name, data.description, data.tools)


@router.post("/assistants/feedback")
def feedback(data: Correction):
    return client_error(supervisor.correct, data.query, data.agent)


# Separate prefix: do not collide with the existing generic Workflow CRUD.
@router.post("/automation/draft")
def draft(data: DraftInput):
    return client_error(workflows.draft_workflow, data.description)


@router.post("/automation/preview")
def preview(data: workflows.WorkflowSpec):
    return client_error(workflows.preview, data)


@router.post("/automation/workflows")
def create(data: workflows.WorkflowSpec):
    return client_error(workflows.save_workflow, data)


@router.get("/automation/workflows")
def workflow_list():
    return workflows.list_workflows()


@router.put("/automation/workflows/{workflow_id}")
def update(workflow_id: str, version: Annotated[int, Query(ge=1)], data: workflows.WorkflowSpec):
    return client_error(workflows.save_workflow, data, workflow_id, version)


@router.post("/automation/workflows/{workflow_id}/run")
def run_workflow(workflow_id: str, data: WorkflowInput):
    return client_error(workflows.start_workflow, workflow_id, data.inputs)


@router.post("/automation/runs/{run_id}/resume")
def resume_workflow(run_id: str):
    return client_error(workflows.advance_workflow, run_id)


@router.get("/runs")
def run_list(limit: Annotated[int, Query(ge=1, le=200)] = 50):
    return store.list_runs(limit)


@router.get("/runs/{run_id}")
def run_details(run_id: str):
    result = client_error(store.get_run, run_id)
    result["audit"] = store.run_audit(run_id)
    return result


@router.get("/monitoring/usage")
def usage():
    return store.report_usage()


@router.get("/monitoring/audit/verify")
def audit():
    return store.verify_audit()


@router.get("/monitoring/alerts")
def alerts():
    with store.db() as conn:
        return [dict(row) for row in conn.execute(
            "SELECT * FROM audit WHERE event LIKE 'alert.%' ORDER BY seq DESC LIMIT 100"
        )]
