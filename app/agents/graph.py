"""M7 graph upgraded with supervisor, bounded tools and durable approvals."""
import json
import sqlite3
import threading
from functools import lru_cache

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.types import Command, interrupt

from app.core.config import config
from app.llm.gateway import get_model
from app.operations import policy, store, supervisor, threads, chat_control, model_runtime
from app.operations.privacy import mask, unmask
from app.operations.ui_runs import trace
from app.operations.ui_memory import context_messages


class AssistantState(MessagesState):
    thread_id: str
    run_id: str
    agent: str
    dry_run: bool
    model_calls: int
    tool_calls: int
    planned: list


LOCK = threading.Lock()


def extract_text(message):
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        block if isinstance(block, str) else block.get("text", "")
        for block in content
        if isinstance(block, str) or isinstance(block, dict)
    )


def reset(state):
    return {"model_calls": 0, "tool_calls": 0, "planned": []}


def safe_message(thread_id, message):
    # Keep message type, ID, tool-call ID and provider-generated signatures.
    changes = {"content": mask(thread_id, message.content)}
    if isinstance(message, AIMessage):
        changes["tool_calls"] = [
            {**call, "args": mask(thread_id, call["args"])}
            for call in message.tool_calls
        ]
        # Older checkpoints may contain raw tool arguments here.
        changes["additional_kwargs"] = mask(thread_id, message.additional_kwargs)
    return message.model_copy(update=changes)


def assistant_node(state):
    if chat_control.cancelled(state["run_id"]):
        return {"messages": [AIMessage(content="Response stopped.")]}
    if state["model_calls"] >= policy.rules()["max_run_model_calls"]:
        return {"messages": [AIMessage(content="Model call limit reached.")]}
    allowed = supervisor.permitted(state["agent"])
    tools = [tool for name, tool in policy.get_tools().items() if name in allowed]
    model = get_model()
    if tools:
        model = model.bind_tools(tools)
    messages = [
        SystemMessage(content=mask(state["thread_id"], supervisor.prompt_for(state["agent"]))),
        *[safe_message(state["thread_id"], msg) for msg in context_messages(state["messages"])],
    ]
    try:
        reply = model_runtime.chat_call(state["run_id"], state["agent"], messages, tools, get_model)
    except Exception:
        if chat_control.cancelled(state["run_id"]):
            return {"messages": [AIMessage(content="Response stopped.")]}
        raise
    if chat_control.cancelled(state["run_id"]):
        reply = AIMessage(content="Response stopped.")
    return {"messages": [reply], "model_calls": state["model_calls"] + 1}


def route_assistant(state):
    return "plan" if getattr(state["messages"][-1], "tool_calls", []) else END


def plan_tools(state):
    calls = state["messages"][-1].tool_calls
    allowed = supervisor.permitted(state["agent"])
    plans = []
    for index, call in enumerate(calls):
        if chat_control.cancelled(state["run_id"]):
            action = {"status": "cancelled", "tool": call["name"]}
        elif state["tool_calls"] + index >= policy.rules()["max_run_tool_calls"]:
            action = {"status": "blocked", "tool": call["name"]}
        else:
            action = policy.plan_action(
                state["run_id"], call["id"], state["agent"], call["name"],
                unmask(state["thread_id"], call["args"]),
                allowed, state["dry_run"],
            )
        plans.append({"call_id": call["id"], **action})
    return {"planned": plans}


def approval_gate(state):
    ids = [item["approval_id"] for item in state["planned"] if item.get("approval_id")]
    if ids:
        # No mutations before interrupt. On resume the node restarts.
        interrupt({"run_id": state["run_id"], "approval_ids": ids})
        if chat_control.cancelled(state["run_id"]):
            threads.request_stop(state["run_id"])
        elif policy.pending(state["run_id"]):
            raise RuntimeError("Decide all outstanding approvals before resuming")
    return {}


def execute_tools(state):
    allowed = supervisor.permitted(state["agent"])
    messages = []
    for action in state["planned"]:
        before = model_runtime.before_action(action)
        if chat_control.cancelled(state["run_id"]):
            result = threads.stopped_tool_result(state["run_id"], action.get("approval_id"))
        else:
            result = policy.execute_action(state["run_id"], state["agent"], action, allowed)
        try:
            model_runtime.action_result(state["run_id"], action, result, before)
        except Exception:
            # Do not rerun an action merely because its presentation ledger failed.
            store.record("action.presentation_failed", state["run_id"], {"tool": action["tool"]})
        messages.append(ToolMessage(
            content=store.encode(result), name=action["tool"],
            tool_call_id=action["call_id"],
        ))
    return {"messages": messages, "tool_calls": state["tool_calls"] + len(messages)}


@lru_cache(maxsize=1)
def get_graph():
    # Same checkpoint file as M7. Finish all old conversations' active runs first.
    connection = sqlite3.connect(
        config.settings.data_dir / "checkpoints.db", check_same_thread=False
    )
    saver = SqliteSaver(connection)
    builder = StateGraph(AssistantState)
    builder.add_node("reset", trace("reset", reset))
    builder.add_node("assistant", trace("assistant", assistant_node))
    builder.add_node("plan", trace("plan", plan_tools))
    builder.add_node("approval_gate", trace("approval_gate", approval_gate))
    builder.add_node("tools", trace("tools", execute_tools))
    builder.add_edge(START, "reset")
    builder.add_edge("reset", "assistant")
    builder.add_conditional_edges("assistant", route_assistant)
    builder.add_edge("plan", "approval_gate")
    builder.add_edge("approval_gate", "tools")
    builder.add_edge("tools", "assistant")
    return builder.compile(checkpointer=saver)


def get_config(thread_id):
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": 40}


def stream_updates(graph, payload, settings, run_id, thread_id):
    try:
        # Buffer provider attempts if fallback is enabled: never mix failed partial tokens with the successful answer.
        buffered_fallback = bool(model_runtime.run_plan(run_id)["fallbacks"])
        while True:
            buffer = ""
            streamed = False
            paused = False
            for mode, update in graph.stream(
                payload, settings, stream_mode=["messages", "updates"]
            ):
                if mode == "messages":
                    if buffered_fallback:
                        continue
                    if chat_control.cancelled(run_id):
                        buffer = ""
                        continue
                    message, meta = update
                    if meta.get("langgraph_node") != "assistant" or not isinstance(message, AIMessageChunk):
                        continue
                    text = extract_text(message)
                    if not text:
                        continue
                    streamed = True
                    buffer += text
                    split = max(buffer.rfind(" "), buffer.rfind("\n"), buffer.rfind("\t")) + 1
                    if split:
                        yield {"type": "chunk", "content": unmask(thread_id, buffer[:split])}
                        buffer = buffer[split:]
                    continue
                if "__interrupt__" in update:
                    paused = True
                    continue
                for node, data in update.items():
                    if node == "assistant":
                        if not chat_control.cancelled(run_id):
                            if buffer:
                                yield {"type": "chunk", "content": unmask(thread_id, buffer)}
                            for message in data.get("messages", []):
                                if getattr(message, "tool_calls", []):
                                    for call in message.tool_calls:
                                        yield {"type": "tool_requested", "tool": call["name"],
                                               "tool_call_id": call["id"]}
                                elif not streamed:
                                    yield {"type": "chunk",
                                           "content": unmask(thread_id, extract_text(message))}
                        buffer = ""
                        streamed = False
                    elif node == "tools":
                        for message in data["messages"]:
                            result = json.loads(message.content)
                            yield {"type": "tool_result", "tool": message.name,
                                   "tool_call_id": message.tool_call_id,
                                   "status": result["status"]}
            if not paused:
                break
            if chat_control.cancelled(run_id):
                # Resolve the durable interrupt with all unstarted approvals revoked.
                threads.request_stop(run_id)
                payload = Command(resume=True)
                continue
            store.set_run(run_id, "waiting_approval")
            yield {"type": "approval_required", "run_id": run_id,
                   "approvals": policy.approvals(run_id, "pending")}
            return
        status = "cancelled" if chat_control.cancelled(run_id) else "completed"
        if status == "cancelled":
            threads.request_stop(run_id)
        store.set_run(run_id, status)
        yield {"type": "run_status", "run_id": run_id, "status": status}
    except Exception as exc:
        store.set_run(run_id, "failed")
        store.record("graph.failed", run_id, {"error": type(exc).__name__})
        raise
    finally:
        threads.touch(thread_id)


def stream_graph(message, thread_id="default", dry_run=False, agent=None):
    threads.validate_id(thread_id)
    with chat_control.reserve(thread_id) as control:
        with chat_control.graph_lock(LOCK, control) as acquired:
            if not acquired or control.event.is_set():
                yield {"type": "run_status", "run_id": None, "status": "cancelled"}
                return
            graph = get_graph()
            actual_thread = "preview-" + store.identifier() if dry_run else thread_id
            settings = get_config(actual_thread)
            if graph.get_state(settings).next:
                raise ValueError("Thread has an unfinished run; resume it first")
            from app.operations.ui_routing import explain
            routing = explain(message,agent)
            if routing["none_fits"]:
                raise ValueError(routing["reason"])
            chosen = "+".join(routing["assistants"])
            if any(name not in supervisor.agent_map() for name in chosen.split("+")):
                raise ValueError("Unknown assistant")
            if not dry_run:
                threads.begin(thread_id, message)
            run_id = store.new_run("chat", actual_thread, {
                "agent": chosen, "dry_run": dry_run, "routing": routing,
                "prompt_version": supervisor.PROMPT_VERSION
            })
            chat_control.bind(control, run_id)
            yield {"type": "run", "run_id": run_id, "thread_id": actual_thread, "agent": chosen}
            payload = {
                "messages": [HumanMessage(content=message, id="lumi-user-"+run_id)], "thread_id": actual_thread,
                "run_id": run_id, "agent": chosen, "dry_run": dry_run,
            }
            yield from stream_updates(graph, payload, settings, run_id, actual_thread)


def resume_graph(thread_id, cancel=False, expected_run_id=None):
    threads.validate_id(thread_id)
    with chat_control.reserve(thread_id) as control:
        with chat_control.graph_lock(LOCK, control) as acquired:
            if not acquired:
                yield {"type": "run_status", "run_id": None, "status": "cancelled"}
                return
            if threads.get(thread_id)["archived"]:
                raise ValueError("Conversation is archived; restore it first")
            graph = get_graph()
            settings = get_config(thread_id)
            state = graph.get_state(settings)
            if not state.next or not state.values.get("run_id"):
                raise ValueError("No paused or interrupted run")
            run_id = state.values["run_id"]
            if expected_run_id is not None and expected_run_id != run_id:
                raise ValueError("Run changed; refresh conversation status")
            if cancel:
                control.event.set()
            chat_control.bind(control, run_id)
            if not control.event.is_set() and policy.pending(run_id):
                raise ValueError("Decide all outstanding approvals before resuming")
            paused = any(task.interrupts for task in state.tasks)
            payload = Command(resume=True) if paused else None
            store.set_run(run_id, "running")
            yield {"type": "run", "run_id": run_id, "thread_id": thread_id}
            yield from stream_updates(graph, payload, settings, run_id, thread_id)


def cancel_graph(thread_id, expected_run_id=None):
    threads.validate_id(thread_id)
    active = chat_control.request(thread_id, expected_run_id)
    if active is not None:
        return active
    # Not currently generating: cancel a persisted paused/interrupted run.
    events = list(resume_graph(thread_id, cancel=True, expected_run_id=expected_run_id))
    return {"status": "cancelled", "events": events}


def ask_graph(message, thread_id="default"):
    events = list(stream_graph(message, thread_id))
    if any(event["type"] == "approval_required" for event in events):
        return "Waiting for approval. Open the approvals API."
    return "".join(e["content"] for e in events if e["type"] == "chunk")
