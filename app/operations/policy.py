"""All AI/workflow tool execution goes through this boundary."""
import hashlib
import json
import time
from pathlib import Path

import yaml
from app.operations import ui_safety

from app.operations.store import (
    db, encode, identifier, now, record, utc_day, report_usage
)


def rules():
    return ui_safety.read()["rules"]


def decision(name, agent=None):
    from app.operations.ui_routing import disabled
    return "blocked" if disabled(name) else ui_safety.decision(rules(),name,agent)


def expiry():
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        rows=conn.execute("SELECT id,run_id FROM approvals WHERE status IN ('pending','approved') AND deadline<=?",(now(),)).fetchall()
        conn.execute("UPDATE approvals SET status='expired' WHERE status IN ('pending','approved') AND deadline<=?",(now(),))
    for row in rows:
        record("approval.expired",row["run_id"],{"approval_id":row["id"],"decision":"denied"})


def make_approval(run_id, key, agent, name, args):
    approval_id = hashlib.sha256(encode([run_id, key]).encode()).hexdigest()
    deadline = now() + rules()["approval_timeout_seconds"]
    with db() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO approvals(id,run_id,agent,tool,args,status,deadline)
            VALUES(?,?,?,?,?,'pending',?)
        """, (approval_id, run_id, agent, name, encode(args), deadline))
        row = conn.execute("SELECT * FROM approvals WHERE id=?",
                           (approval_id,)).fetchone()
        if (row["tool"], row["args"], row["agent"]) != (name, encode(args), agent):
            raise ValueError("Approval contents changed")
    record("approval.requested", run_id, {"approval_id": approval_id, "tool": name})
    return approval_id


def approvals(run_id=None, status=None):
    expiry()
    query = "SELECT * FROM approvals WHERE 1=1"
    values = []
    if run_id:
        query += " AND run_id=?"
        values.append(run_id)
    if status:
        query += " AND status=?"
        values.append(status)
    query += " ORDER BY deadline DESC LIMIT 200"
    with db() as conn:
        rows = conn.execute(query, values).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["args"] = json.loads(item["args"])
        item["result"] = json.loads(item["result"]) if item["result"] else None
        result.append(item)
    return result


def decide(approval_id, approve):
    expiry()
    status = "approved" if approve else "rejected"
    with db() as conn:
        cursor = conn.execute(
            """UPDATE approvals SET status=?
               WHERE id=? AND status='pending' AND deadline>?""",
            (status, approval_id, now()),
        )
        if cursor.rowcount != 1:
            raise ValueError("Approval missing, expired or already decided")
        row = conn.execute("SELECT run_id FROM approvals WHERE id=?",
                           (approval_id,)).fetchone()
    record("approval." + status, row["run_id"], {"approval_id": approval_id})
    return {"id": approval_id, "status": status}


def get_tools():
    # Existing M7 tools; keep their implementations unchanged.
    from app.agents.tools import BASE_TOOLS
    from app.agents.ui_memory_tools import remember_preference, recall_preferences, find_preference
    from app.agents.reminder_tools import REMINDER_TOOLS
    from app.knowledge.secure_tools import search_knowledge, read_workspace_file, list_workspace_files
    replacements = [search_knowledge, read_workspace_file, list_workspace_files, remember_preference, recall_preferences, find_preference]
    names = {tool.name for tool in replacements}
    previous = [tool for tool in [*BASE_TOOLS, *REMINDER_TOOLS] if tool.name not in names]
    return {tool.name: tool for tool in [*previous, *replacements]}


def validate_args(tool, args):
    if not isinstance(args, dict):
        raise ValueError("Tool arguments must be an object")
    schema = tool.get_input_schema()
    if not set(args) <= set(schema.model_fields):
        raise ValueError("Unknown tool arguments")
    return schema.model_validate(args).model_dump(mode="json")


def plan_action(run_id, key, agent, name, args, allowed, dry_run=False):
    dry_run = dry_run or ui_safety.dry_run(run_id)
    with ui_safety.LOCK:
        mode = decision(name, agent)
        reason = ""
        if mode == "blocked" or name not in allowed:
            result = {"status": "blocked", "tool": name}
            reason = "Blocked by global rule or assistant scope"
        else:
            tool = get_tools().get(name)
            if not tool:
                result = {"status": "blocked", "tool": name}
                reason = "Tool unavailable"
            else:
                try:
                    args = validate_args(tool, args)
                except Exception:
                    result = {"status": "invalid", "tool": name}
                    reason = "Invalid tool arguments"
                else:
                    from app.operations.ui_routing import plugin_scope
                    reason = plugin_scope(agent,name,args) or ui_safety.path_reason(name, args)
                    if reason:
                        result = {"status": "blocked", "tool": name}
                    else:
                        result = {"status": "ready", "tool": name, "args": args}
                        reason = "Allowed by current policy"
                        if mode == "approval":
                            reason = "User decision required before execution"
                            if dry_run:
                                result["status"] = "would_require_approval"
                            else:
                                result["approval_id"] = make_approval(run_id, key, agent, name, args)
                                result["status"] = "awaiting_approval"
                        elif dry_run:
                            result["status"] = "would_execute"
        ui_safety.record_plan(run_id,key,agent,name,args if isinstance(args,dict) else {},result,dry_run,mode,reason)
        return result


def pending(run_id):
    expiry()
    with db() as conn:
        return bool(conn.execute(
            "SELECT 1 FROM approvals WHERE run_id=? AND status='pending' LIMIT 1",
            (run_id,)
        ).fetchone())


def invoke_read(run_id, tool, args):
    record("tool.started", run_id, {"tool": tool.name})
    if tool.name in {"read_workspace_file", "list_workspace_files", "search_knowledge"}:
        with db() as conn:
            count = conn.execute("""
                SELECT COUNT(*) FROM audit WHERE event='tool.file_access' AND stamp>=?
            """, (utc_day(),)).fetchone()[0]
        record("tool.file_access", run_id, {"tool": tool.name})
        if count + 1 == rules()["file_reads_alert_threshold"]:
            record("alert.unusual_file_access", run_id, {"daily_calls": count + 1})
    try:
        from app.operations.ui_memory import RUN
        token = RUN.set(run_id)
        try:
            result = tool.invoke(args)
        finally:
            RUN.reset(token)
        record("tool.succeeded", run_id, {"tool": tool.name})
        return {"status": "completed", "result": result}
    except Exception as exc:
        record("tool.failed", run_id, {"tool": tool.name, "error": type(exc).__name__})
        return {"status": "failed", "error": type(exc).__name__}


def execute_action(run_id, agent, action, allowed):
    with ui_safety.LOCK:
        if ui_safety.dry_run(run_id):
            return {"status": "dry_run", "reason": "Dry-run ledger prevents tool execution"}
        if action["tool"] not in allowed or decision(action["tool"],agent)=="blocked":
            record("policy.blocked",run_id,{"actor":agent,"tool":action["tool"],"decision":"blocked","reason":"Current policy"})
            return {"status":"blocked","reason":"Current policy"}
        from app.operations.ui_routing import plugin_scope
        reason=plugin_scope(agent,action["tool"],action.get("args",{})) or ui_safety.path_reason(action["tool"],action.get("args",{}))
        if reason:
            record("alert.denied_file_access",run_id,{"actor":agent,"tool":action["tool"],"reason":reason})
            return {"status":"blocked","reason":reason}
        return _execute_action(run_id,agent,action,allowed)


def _execute_action(run_id, agent, action, allowed):
    name = action["tool"]
    mode = decision(name,agent)
    tool = get_tools().get(name)
    if name not in allowed or not tool or mode == "blocked":
        return {"status": "blocked"}
    if action["status"] not in {"ready", "awaiting_approval"}:
        return {"status": action["status"]}
    if mode == "allow" and not action.get("approval_id"):
        return invoke_read(run_id, tool, action["args"])
    approval_id = action.get("approval_id")
    if not approval_id:
        return {"status": "blocked", "reason": "Approval required by current rules"}

    # Atomic claim: an approved action can only start once.
    expiry()
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM approvals WHERE id=?",
                           (approval_id,)).fetchone()
        if not row or (row["run_id"], row["agent"], row["tool"], row["args"]) != (
            run_id, agent, name, encode(action["args"])
        ):
            return {"status": "blocked", "reason": "Approval mismatch"}
        if row["status"] in {"completed", "failed"}:
            return json.loads(row["result"])
        if row["status"] == "executing":
            return {"status": "uncertain", "reason": "Check records; do not retry automatically"}
        if row["status"] != "approved":
            return {"status": row["status"]}
        if row["deadline"] <= now():
            conn.execute("UPDATE approvals SET status='expired' WHERE id=?",
                         (approval_id,))
            return {"status": "expired"}
        conn.execute("UPDATE approvals SET status='executing' WHERE id=?",
                     (approval_id,))
    result = invoke_read(run_id, tool, action["args"])
    # A crash between execution and this commit leaves 'executing', not a retry.
    status = "completed" if result["status"] == "completed" else "failed"
    with db() as conn:
        conn.execute("UPDATE approvals SET status=?,result=? WHERE id=?",
                     (status, encode(result), approval_id))
    return result


def model_call(run_id, agent, model, messages):
    policy = rules()
    call_id = identifier()
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        ui_safety.budget(conn,policy,policy.get("input_usd_per_million"),policy.get("output_usd_per_million"))
        count = conn.execute("SELECT COUNT(*) FROM usage WHERE stamp>=?",
                             (utc_day(),)).fetchone()[0]
        if count >= policy["max_daily_model_calls"]:
            raise RuntimeError("Daily model call limit reached")
        run_count = conn.execute("SELECT COUNT(*) FROM usage WHERE run_id=?",
                                 (run_id,)).fetchone()[0]
        if run_count >= policy["max_run_model_calls"]:
            raise RuntimeError("Run model call limit reached")
        conn.execute("""
            INSERT INTO usage(id,run_id,agent,stamp,status) VALUES(?,?,?,?,'running')
        """, (call_id, run_id, agent, now()))
    started = time.monotonic()
    try:
        ui_safety.outbound(call_id,run_id,agent,None,None,messages)
        reply = model.invoke(messages)
        usage = getattr(reply, "usage_metadata", None) or {}
        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")
        rates = (policy["input_usd_per_million"], policy["output_usd_per_million"])
        cost = None
        if None not in (input_tokens, output_tokens, *rates):
            cost = (input_tokens * rates[0] + output_tokens * rates[1]) / 1_000_000
        with db() as conn:
            conn.execute("""
                UPDATE usage SET input_tokens=?,output_tokens=?,estimated_usd=?,
                    latency_ms=?,status='completed' WHERE id=?
            """, (input_tokens, output_tokens, cost,
                  int((time.monotonic()-started)*1000), call_id))
        total = report_usage()["estimated_usd"]
        if total is not None and total >= policy["daily_cost_alert_usd"]:
            record("alert.spend", run_id, {"known_estimated_usd": total})
        record("model.completed", run_id, {"agent": agent, "call_id": call_id})
        return reply
    except Exception as exc:
        with db() as conn:
            conn.execute("UPDATE usage SET status='failed',latency_ms=? WHERE id=?",
                         (int((time.monotonic()-started)*1000), call_id))
        record("model.failed", run_id, {"agent": agent, "error": type(exc).__name__})
        raise
