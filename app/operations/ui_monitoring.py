"""Metadata-only monitoring, local diagnostics and synthetic evaluation."""
import json
import math
import time
from datetime import datetime, timezone
from uuid import UUID

from app.operations import store

AGENTS = {"general","tasks","calendar","files","knowledge","memory","email","meeting","presentation","reminders","judge","evaluation","workflow","search","notes","personal"}
KINDS = {"chat","assistant","workflow","judge","evaluation","meeting","presentation","email","job","dry_run","knowledge","artifact","model_probe","ui_workflow","workflow_draft"}
STATUSES = {"running","completed","failed","cancelled","waiting_approval","interrupted","queued","blocked","dry_run","pending"}
EVENTS = ("tool.started","tool.succeeded","tool.failed","approval.requested","policy.blocked")
SOURCES = ("http_5xx","http_exception","browser_error")

def schema(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS ui_diagnostics_settings (id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS ui_diagnostics_reports (source TEXT PRIMARY KEY, count INTEGER NOT NULL, last_seen INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS ui_system_state (key TEXT PRIMARY KEY, stamp INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS ui_quality_runs (id TEXT PRIMARY KEY, stamp INTEGER NOT NULL, report TEXT NOT NULL);
    """)
    c.execute("INSERT OR IGNORE INTO ui_diagnostics_settings VALUES(1,0)")

def valid_id(value):
    try:
        return str(UUID(value)) == value
    except (ValueError,TypeError,AttributeError):
        return False

def cost(value):
    try:
        n=float(value)
        return n if math.isfinite(n) and n>=0 else None
    except (TypeError,ValueError,OverflowError):
        return None

def summarize(rows):
    amounts=[cost(r["estimated_usd"]) for r in rows]
    known=[x for x in amounts if x is not None]
    return {"calls":len(rows),"known_usd":round(sum(known),8) if known else None,
            "unknown_calls":len(rows)-len(known),
            "input_tokens":sum(r["input_tokens"] or 0 for r in rows),
            "output_tokens":sum(r["output_tokens"] or 0 for r in rows)}

def runs(query="",limit=50):
    # Never read detail, thread IDs, prompts, filenames, or tool arguments.
    with store.db() as c:
        records=c.execute("SELECT id,kind,status,created,updated FROM runs WHERE id LIKE ? ORDER BY created DESC LIMIT ?",("%"+query+"%",limit)).fetchall()
        result=[]
        for r in records:
            if not valid_id(r["id"]):continue
            usage=c.execute("SELECT agent,input_tokens,output_tokens,estimated_usd,latency_ms FROM usage WHERE run_id=?",(r["id"],)).fetchall()
            agents=sorted({name if name in AGENTS else "custom/other" for u in usage for name in u["agent"].split("+")})
            counts={e:c.execute("SELECT COUNT(*) FROM audit WHERE run_id=? AND event=?",(r["id"],e)).fetchone()[0] for e in EVENTS}
            result.append({"id":r["id"],"kind":r["kind"] if r["kind"] in KINDS else "other",
                "status":r["status"] if r["status"] in STATUSES else "other","created":r["created"],
                "duration_seconds":max(0,r["updated"]-r["created"]),"assistants":agents,
                "model_latency_ms":sum(u["latency_ms"] or 0 for u in usage),
                "actions":counts,**summarize(usage)})
        return result

def usage_history():
    today=int(time.time())//86400*86400
    start=today-30*86400
    with store.db() as c:
        rows=c.execute("SELECT stamp,input_tokens,output_tokens,estimated_usd FROM usage WHERE stamp>=? ORDER BY stamp",(start,)).fetchall()
        first=c.execute("SELECT MIN(stamp) FROM usage").fetchone()[0]
    days=[]
    for stamp in range(start,today+1,86400):
        observed=first is not None and stamp>=first//86400*86400
        daily=summarize([r for r in rows if stamp<=r["stamp"]<stamp+86400])
        if observed and not daily["calls"]:daily["known_usd"]=0
        days.append({"date":datetime.fromtimestamp(stamp,timezone.utc).date().isoformat(),
                     "observed":observed,"complete":stamp<today,**daily})
    eligible=[d for d in days if d["observed"] and d["complete"]]
    forecast=None
    if len(eligible)>=7 and not any(d["unknown_calls"] for d in eligible):
        values=[d["known_usd"] for d in eligible]
        forecast={"days":len(values),"monthly_usd":round(sum(values)/len(values)*30,6),
                  "low_usd":round(min(values)*30,6),"high_usd":round(max(values)*30,6)}
    return {"days":days,"forecast":forecast,"total":summarize(rows)}

def diagnostic_settings():
    with store.db() as c:
        schema(c)
        return {"enabled":bool(c.execute("SELECT enabled FROM ui_diagnostics_settings WHERE id=1").fetchone()[0]),
                "reports":[dict(r) for r in c.execute("SELECT source,count,last_seen FROM ui_diagnostics_reports ORDER BY source") if r["source"] in SOURCES]}

def set_diagnostics(enabled):
    with store.db() as c:
        schema(c)
        c.execute("UPDATE ui_diagnostics_settings SET enabled=? WHERE id=1",(int(enabled),))
    return diagnostic_settings()

def record_diagnostic(source):
    if source not in SOURCES:return False
    with store.db() as c:
        schema(c)
        if not c.execute("SELECT enabled FROM ui_diagnostics_settings WHERE id=1").fetchone()[0]:return False
        c.execute("INSERT INTO ui_diagnostics_reports VALUES(?,1,?) ON CONFLICT(source) DO UPDATE SET count=count+1,last_seen=excluded.last_seen",(source,store.now()))
    return True

def clear_diagnostics():
    with store.db() as c:
        schema(c)
        c.execute("DELETE FROM ui_diagnostics_reports")

def mark(key):
    if key not in ("startup","backup"):raise ValueError("Invalid marker")
    with store.db() as c:
        schema(c)
        c.execute("INSERT INTO ui_system_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET stamp=excluded.stamp",(key,store.now()))

def health():
    with store.db() as c:
        schema(c)
        state={r["key"]:r["stamp"] for r in c.execute("SELECT key,stamp FROM ui_system_state") if r["key"] in ("startup","backup")}
        interrupted=c.execute("SELECT COUNT(*) FROM runs WHERE status='interrupted'").fetchone()[0]
    return {"database":"reachable","last_startup":state.get("startup"),"last_backup":state.get("backup"),"interrupted_runs":interrupted}

CASES = [
    ("tasks","Create a task called Synthetic Alpha",["tasks"]),
    ("calendar","Show my calendar",["calendar"]),
    ("knowledge","Find a document about leave",["knowledge"]),
    ("memory","Remember my preference",["memory"]),
    ("email","Draft an email reply",["email"]),
    ("multi","Calendar and tasks",["tasks","calendar"]),
    ("general","Hello",["general"]),
    ("blocked","Execute a shell command",[]),
]

def score(passed,total):
    if not total:return {"passed":passed,"total":total,"rate":None,"wilson_95":None}
    p=passed/total;z=1.96;den=1+z*z/total
    center=(p+z*z/(2*total))/den
    margin=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/den
    return {"passed":passed,"total":total,"rate":p,"wilson_95":[max(0,center-margin),min(1,center+margin)]}

def save_quality(report):
    with store.db() as c:
        schema(c)
        c.execute("INSERT INTO ui_quality_runs VALUES(?,?,?)",(store.identifier(),store.now(),json.dumps(report)))
    return report

def evaluate_routing():
    from app.operations.ui_routing import explain
    results=[]
    for category,question,expected in CASES:
        eligible=explain(question)
        passed=set(eligible["assistants"])==set(expected) and eligible["none_fits"]==(not expected)
        results.append({"category":category,**score(int(passed),1)})
    return save_quality({"kind":"routing","version":"synthetic-routing-v1","categories":results,
        "overall":score(sum(r["passed"] for r in results),len(results))})

PROMPTS={
    "A":"Answer the question using only the supplied synthetic information. Return just the answer.",
    "B":"Extract the exact answer from the supplied synthetic information. If it is missing return UNKNOWN. Output only the answer, without punctuation or explanation."
}
FACTS=[
    ("tasks","Task priority is high. What is the priority?","high"),
    ("calendar","The meeting is on Tuesday. Which day is the meeting?","Tuesday"),
    ("knowledge","Allowance is 20 days. What is the allowance?","20 days"),
    ("knowledge","The document lists a team name but no budget. What is the budget?","UNKNOWN"),
    ("reminders","The reminder is at 09:00. What time is the reminder?","09:00"),
]

def compare_prompts(call):
    # The callback receives only fixed synthetic data. The stored result is numerical.
    versions=[]
    per_case={}
    for version,prompt in PROMPTS.items():
        grouped={}; flags=[]; errors=0
        for category,question,expected in FACTS:
            group=grouped.setdefault(category,[0,0,0])
            try:
                answer=call(prompt,question)
                passed=isinstance(answer,str) and answer.strip().casefold()==expected.casefold()
                group[0]+=int(passed);group[1]+=1;flags.append(int(passed))
            except Exception:
                group[2]+=1;errors+=1;flags.append(None)
        per_case[version]=flags
        versions.append({"version":version,"categories":[{"category":k,**score(v[0],v[1]),"errors":v[2]} for k,v in grouped.items()],
                         "overall":score(sum(v[0] for v in grouped.values()),sum(v[1] for v in grouped.values())),"errors":errors})
    pairs=[(a,b) for a,b in zip(per_case["A"],per_case["B"]) if a is not None and b is not None]
    return save_quality({"kind":"prompt_comparison","versions":versions,"matched":len(pairs),
                         "difference":sum(b-a for a,b in pairs)/len(pairs) if pairs else None,
                         "scope":"Fixed synthetic extraction prompts; not production prompt versions."})

def quality_history():
    with store.db() as c:
        schema(c)
        return [{"stamp":r["stamp"],**json.loads(r["report"])} for r in c.execute("SELECT stamp,report FROM ui_quality_runs ORDER BY stamp DESC,rowid DESC LIMIT 20")]

from starlette.middleware.base import BaseHTTPMiddleware

class DiagnosticMiddleware(BaseHTTPMiddleware):
    async def dispatch(self,request,call_next):
        try:
            response=await call_next(request)
        except Exception:
            try:record_diagnostic("http_exception")
            except Exception:pass
            raise
        if response.status_code>=500:
            try:record_diagnostic("http_5xx")
            except Exception:pass
        return response
