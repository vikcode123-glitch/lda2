"""UI-facing conversation and dashboard endpoints."""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from langchain_core.messages import AIMessage, HumanMessage

from app.agents import graph
from app.operations import chat_control, dashboard, policy, store, threads
from app.operations.privacy import unmask

router = APIRouter(prefix="/api", tags=["conversation and dashboard"])


class CreateThread(BaseModel):
    title: str = Field(default=threads.NEW_TITLE, min_length=1, max_length=120)


class RenameThread(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class CancelThread(BaseModel):
    run_id: str | None = None


def call(fn, *args):
    try:
        return fn(*args)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


def status(thread_id):
    item = threads.get(thread_id)
    active = chat_control.active_info(thread_id)
    snapshot = graph.get_graph().get_state(graph.get_config(thread_id))
    needs_resume = bool(snapshot.next)
    latest = threads.latest_run(thread_id)
    run_id = active["run_id"] if active else (
        (snapshot.values.get("run_id") if needs_resume else None) or (latest["id"] if latest else None)
    )
    pending = policy.approvals(run_id, "pending") if run_id else []
    if active:
        state = active["status"]
    elif needs_resume:
        if run_id and threads.stop_requested(run_id):
            state = "cancel_requested"
        else:
            state = "waiting_approval" if pending else "interrupted"
    else:
        state = "idle"
    return {
        **item, "status": state, "run_id": run_id,
        "last_run_status": latest["status"] if latest else None,
        "is_running": active is not None,
        "needs_resume": needs_resume,
        "can_send": not item["archived"] and active is None and not needs_resume,
        "can_resume": not item["archived"] and active is None and needs_resume and not pending,
        "pending_approvals": pending,
    }


def transcript(thread_id, limit, offset):
    threads.get(thread_id)
    snapshot = graph.get_graph().get_state(graph.get_config(thread_id))
    visible = []
    for i, message in enumerate(snapshot.values.get("messages", [])):
        if not isinstance(message, (HumanMessage, AIMessage)):
            continue
        content = unmask(thread_id, graph.extract_text(message))
        if not content.strip():
            continue
        visible.append({"id": message.id or str(i), "role": "user" if isinstance(
            message, HumanMessage) else "assistant", "content": content,
            "run_id": message.id[10:] if isinstance(message, HumanMessage) and isinstance(message.id, str) and message.id.startswith("lumi-user-") else None})
    # Latest page by default, chronological order within each page.
    end = max(0, len(visible) - offset)
    start = max(0, end - limit)
    return {"thread_id": thread_id, "messages": visible[start:end],
            "total": len(visible), "has_more": start > 0}


def set_archived(thread_id, archived):
    with chat_control.reserve(thread_id):
        threads.get(thread_id)
        if archived and graph.get_graph().get_state(graph.get_config(thread_id)).next:
            raise ValueError("Finish or cancel the interrupted run before archiving")
        return threads.archive(thread_id, archived)


@router.post("/threads", status_code=201)
def create(data: CreateThread):
    return call(threads.create, data.title)


@router.get("/threads")
def list_threads(archived: bool = False, limit: int = Query(100, ge=1, le=200),
                 offset: int = Query(0, ge=0)):
    return {"threads": threads.list_threads(archived, limit, offset)}


@router.get("/threads/{thread_id}")
def get_thread(thread_id: str):
    return call(status, thread_id)


@router.get("/threads/{thread_id}/messages")
def messages(thread_id: str, limit: int = Query(100, ge=1, le=200),
             offset: int = Query(0, ge=0)):
    return call(transcript, thread_id, limit, offset)


@router.patch("/threads/{thread_id}")
def rename(thread_id: str, data: RenameThread):
    return call(threads.rename, thread_id, data.title)


@router.post("/threads/{thread_id}/archive")
def archive(thread_id: str):
    return call(set_archived, thread_id, True)


@router.post("/threads/{thread_id}/restore")
def restore(thread_id: str):
    return call(set_archived, thread_id, False)


@router.post("/threads/{thread_id}/cancel")
def cancel(thread_id: str, data: CancelThread):
    return call(graph.cancel_graph, thread_id, data.run_id)


@router.get("/dashboard/overview")
def overview():
    return dashboard.overview()
