"""Lumi frontend milestone 10: preview or apply from project root."""
import argparse
from pathlib import Path
from datetime import datetime, timezone
import shutil

FILES = {'tests/test_ui_monitoring.py': 'import json\n'
                                'from types import SimpleNamespace\n'
                                'from pathlib import Path\n'
                                'import time\n'
                                'import pytest\n'
                                'from fastapi import FastAPI\n'
                                'from fastapi.testclient import TestClient\n'
                                'from app.operations import store,ui_monitoring as '
                                'monitor,ui_shipping,access\n'
                                'from app.api.ui_monitoring import router\n'
                                '\n'
                                '@pytest.fixture(autouse=True)\n'
                                'def local(tmp_path,monkeypatch):\n'
                                '    '
                                'monkeypatch.setattr(store,"config",SimpleNamespace(settings=SimpleNamespace(data_dir=tmp_path)))\n'
                                '    '
                                'monkeypatch.setattr(access,"config",SimpleNamespace(settings=SimpleNamespace(data_dir=tmp_path)))\n'
                                '    monkeypatch.delenv("ASSISTANT_API_TOKEN",raising=False)\n'
                                '\n'
                                'def test_monitor_no_private_content():\n'
                                '    run=store.new_run("chat","private-thread",{"prompt":"PRIVATE"})\n'
                                '    store.record("tool.succeeded",run,{"args":"SECRET"})\n'
                                '    with store.db() as c:\n'
                                '        c.execute("INSERT INTO usage '
                                'VALUES(?,?,?,?,?,?,?,?,?)",(store.identifier(),run,"SECRET_AGENT",store.now(),12,5,.002,10,"completed"))\n'
                                '    rows=monitor.runs(run[:8])\n'
                                '    assert len(rows)==1 and rows[0]["actions"]["tool.succeeded"]==1\n'
                                '    assert rows[0]["known_usd"]==.002\n'
                                '    assert "SECRET" not in json.dumps(rows) and "PRIVATE" not in '
                                'json.dumps(rows)\n'
                                '    assert rows[0]["assistants"]==["custom/other"]\n'
                                '\n'
                                'def test_cost_forecast_and_unknown():\n'
                                '    first=(store.now()//86400-10)*86400+1\n'
                                '    with store.db() as c:\n'
                                '        for i in range(10):\n'
                                '            c.execute("INSERT INTO usage '
                                'VALUES(?,?,?,?,?,?,?,?,?)",(store.identifier(),"x","general",first+i*86400,10,10,.1,10,"completed"))\n'
                                '    assert monitor.usage_history()["forecast"]["monthly_usd"]==3\n'
                                '    with store.db() as c:\n'
                                '        c.execute("UPDATE usage SET estimated_usd=NULL WHERE '
                                'stamp=?",(first+86400,))\n'
                                '    assert monitor.usage_history()["forecast"] is None\n'
                                '\n'
                                'def test_diagnostic_consent():\n'
                                '    assert not monitor.diagnostic_settings()["enabled"]\n'
                                '    assert not monitor.record_diagnostic("browser_error")\n'
                                '    monitor.set_diagnostics(True)\n'
                                '    assert monitor.record_diagnostic("browser_error")\n'
                                '    assert not monitor.record_diagnostic("secret")\n'
                                '    assert monitor.diagnostic_settings()["reports"][0]["count"]==1\n'
                                '    monitor.set_diagnostics(False)\n'
                                '    assert not monitor.record_diagnostic("browser_error")\n'
                                '    monitor.clear_diagnostics()\n'
                                '    assert monitor.diagnostic_settings()["reports"]==[]\n'
                                '\n'
                                'def test_quality_comparison_no_raw_text():\n'
                                '    report=monitor.compare_prompts(lambda prompt,q: "high" if "priority" in '
                                'q else "wrong")\n'
                                '    assert report["matched"]==5 and report["difference"]==0\n'
                                '    assert report["versions"][0]["overall"]["passed"]==1\n'
                                '    assert "Task priority" not in json.dumps(monitor.quality_history())\n'
                                '\n'
                                'def test_shipping_and_auth(tmp_path,monkeypatch):\n'
                                '    dist=tmp_path/"dist"\n'
                                '    dist.mkdir();(dist/"index.html").write_text("Lumi SPA")\n'
                                '    (dist/"assets").mkdir();(dist/"assets/example.js").write_text("/* '
                                'bundle */")\n'
                                '    monkeypatch.setattr(ui_shipping,"DIST",dist)\n'
                                '    app=FastAPI()\n'
                                '    app.add_middleware(access.LocalAccessMiddleware)\n'
                                '    app.include_router(router)\n'
                                '    ui_shipping.install(app)\n'
                                '    client=TestClient(app)\n'
                                '    assert client.get("/tasks").text=="Lumi SPA"\n'
                                '    assert client.get("/assets/example.js").status_code==200\n'
                                '    assert client.get("/api/ui/monitoring/health").status_code==401\n'
                                '    assert client.get("/data/api_token").status_code==401\n'
                                '    headers={"X-Assistant-Token":access.local_token()}\n'
                                '    assert '
                                'client.get("/api/does-not-exist",headers=headers).status_code==404\n'
                                '    assert '
                                'client.get("/api/ui/monitoring/health",headers=headers).json()["database"]=="reachable"\n'
                                '    assert '
                                'client.post("/api/ui/monitoring/diagnostics",headers=headers,json={"source":"browser_error","message":"private"}).status_code==422\n'
                                '\n'
                                'def test_real_routing():\n'
                                '    report=monitor.evaluate_routing()\n'
                                '    assert report["overall"]["total"]==8\n'
                                '    assert report["overall"]["passed"]==8\n',
 'scripts/backup_lumi.py': '"""Offline SQLite backup. Stop the backend and other local writers first."""\n'
                           'import sqlite3\n'
                           'from contextlib import closing\n'
                           'from datetime import datetime, timezone\n'
                           'from app.operations import ui_data,ui_monitoring\n'
                           '\n'
                           'def backup():\n'
                           '    with ui_data.server_guard():\n'
                           '        folder=ui_data.root()/"backups"\n'
                           '        if folder.is_symlink():raise RuntimeError("Unsafe backup directory")\n'
                           '        '
                           'destination=folder/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")\n'
                           '        destination.mkdir(parents=True,exist_ok=False)\n'
                           '        count=0\n'
                           '        try:\n'
                           '            for name in ui_data.DBS:\n'
                           '                source=ui_data.checked(name)\n'
                           '                if not source.exists():continue\n'
                           '                with '
                           'closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as reader:\n'
                           '                    with closing(sqlite3.connect(destination/name)) as writer:\n'
                           '                        reader.backup(writer)\n'
                           '                count+=1\n'
                           '            if not count:raise RuntimeError("No databases exist")\n'
                           '            (destination/"COMPLETE").write_text(str(count),encoding="utf-8")\n'
                           '            ui_monitoring.mark("backup")\n'
                           '        except Exception:\n'
                           '            print("Backup failed; do not restore the incomplete backup.")\n'
                           '            raise\n'
                           '        return destination\n'
                           '\n'
                           'if __name__=="__main__":print("Private database backup:",backup())\n',
 'scripts/start_lumi.py': '"""Run from project root: python -m scripts.start_lumi --build"""\n'
                          'import argparse\n'
                          'import os\n'
                          'from pathlib import Path\n'
                          'import subprocess\n'
                          'import uvicorn\n'
                          '\n'
                          'def main():\n'
                          '    p=argparse.ArgumentParser()\n'
                          '    p.add_argument("--build",action="store_true")\n'
                          '    a=p.parse_args()\n'
                          '    root=Path(__file__).resolve().parents[1]\n'
                          '    frontend=root/"frontend"\n'
                          '    os.chdir(root)\n'
                          '    if a.build:\n'
                          '        if not (frontend/"public/Lumi_Assets/tokens/tokens.css").is_file():\n'
                          '            p.error("Copy your supplied Lumi_Assets folder to frontend/public '
                          'first.")\n'
                          '        subprocess.run(["npm.cmd" if os.name=="nt" else '
                          '"npm","run","build"],cwd=frontend,check=True)\n'
                          '    if not (frontend/"dist/index.html").is_file():\n'
                          '        p.error("Build frontend first with --build.")\n'
                          '    if not (frontend/"dist/Lumi_Assets/tokens/tokens.css").is_file():\n'
                          '        p.error("Built assets missing. Copy Lumi_Assets and rebuild.")\n'
                          '    print("Open http://127.0.0.1:8000 — use your local access token.")\n'
                          '    uvicorn.run("app.main:app",host="127.0.0.1",port=8000)\n'
                          '\n'
                          'if __name__=="__main__":main()\n',
 'scripts/compare_lumi_prompts.py': '"""Optional paid experiment using only synthetic examples."""\n'
                                    'import argparse\n'
                                    'from app.operations import store,policy,ui_monitoring\n'
                                    '\n'
                                    'def main():\n'
                                    '    p=argparse.ArgumentParser()\n'
                                    '    p.add_argument("--consent",action="store_true",help="Allow up to '
                                    'ten billed calls using fixed synthetic text.")\n'
                                    '    a=p.parse_args()\n'
                                    '    if not a.consent:p.error("Explicit --consent is required. No '
                                    'private documents will be supplied.")\n'
                                    '    from app.llm.gateway import get_model\n'
                                    '    from langchain_core.messages import SystemMessage,HumanMessage\n'
                                    '    model=get_model()\n'
                                    '    def call(prompt,question):\n'
                                    '        run=store.new_run("evaluation","synthetic-evaluation")\n'
                                    '        try:\n'
                                    '            '
                                    'reply=policy.model_call(run,"evaluation",model,[SystemMessage(content=prompt),HumanMessage(content=question)])\n'
                                    '            store.set_run(run,"completed")\n'
                                    '            return reply.content\n'
                                    '        except Exception:\n'
                                    '            store.set_run(run,"failed")\n'
                                    '            raise\n'
                                    '    report=ui_monitoring.compare_prompts(call)\n'
                                    '    print(report)\n'
                                    '\n'
                                    'if __name__=="__main__":main()\n',
 'app/operations/ui_monitoring.py': '"""Metadata-only monitoring, local diagnostics and synthetic '
                                    'evaluation."""\n'
                                    'import json\n'
                                    'import math\n'
                                    'import time\n'
                                    'from datetime import datetime, timezone\n'
                                    'from uuid import UUID\n'
                                    '\n'
                                    'from app.operations import store\n'
                                    '\n'
                                    'AGENTS = '
                                    '{"general","tasks","calendar","files","knowledge","memory","email","meeting","presentation","reminders","judge","evaluation","workflow","search","notes","personal"}\n'
                                    'KINDS = '
                                    '{"chat","assistant","workflow","judge","evaluation","meeting","presentation","email","job","dry_run","knowledge","artifact","model_probe","ui_workflow","workflow_draft"}\n'
                                    'STATUSES = '
                                    '{"running","completed","failed","cancelled","waiting_approval","interrupted","queued","blocked","dry_run","pending"}\n'
                                    'EVENTS = '
                                    '("tool.started","tool.succeeded","tool.failed","approval.requested","policy.blocked")\n'
                                    'SOURCES = ("http_5xx","http_exception","browser_error")\n'
                                    '\n'
                                    'def schema(c):\n'
                                    '    c.executescript("""\n'
                                    '    CREATE TABLE IF NOT EXISTS ui_diagnostics_settings (id INTEGER '
                                    'PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL);\n'
                                    '    CREATE TABLE IF NOT EXISTS ui_diagnostics_reports (source TEXT '
                                    'PRIMARY KEY, count INTEGER NOT NULL, last_seen INTEGER NOT NULL);\n'
                                    '    CREATE TABLE IF NOT EXISTS ui_system_state (key TEXT PRIMARY KEY, '
                                    'stamp INTEGER NOT NULL);\n'
                                    '    CREATE TABLE IF NOT EXISTS ui_quality_runs (id TEXT PRIMARY KEY, '
                                    'stamp INTEGER NOT NULL, report TEXT NOT NULL);\n'
                                    '    """)\n'
                                    '    c.execute("INSERT OR IGNORE INTO ui_diagnostics_settings '
                                    'VALUES(1,0)")\n'
                                    '\n'
                                    'def valid_id(value):\n'
                                    '    try:\n'
                                    '        return str(UUID(value)) == value\n'
                                    '    except (ValueError,TypeError,AttributeError):\n'
                                    '        return False\n'
                                    '\n'
                                    'def cost(value):\n'
                                    '    try:\n'
                                    '        n=float(value)\n'
                                    '        return n if math.isfinite(n) and n>=0 else None\n'
                                    '    except (TypeError,ValueError,OverflowError):\n'
                                    '        return None\n'
                                    '\n'
                                    'def summarize(rows):\n'
                                    '    amounts=[cost(r["estimated_usd"]) for r in rows]\n'
                                    '    known=[x for x in amounts if x is not None]\n'
                                    '    return {"calls":len(rows),"known_usd":round(sum(known),8) if known '
                                    'else None,\n'
                                    '            "unknown_calls":len(rows)-len(known),\n'
                                    '            "input_tokens":sum(r["input_tokens"] or 0 for r in rows),\n'
                                    '            "output_tokens":sum(r["output_tokens"] or 0 for r in '
                                    'rows)}\n'
                                    '\n'
                                    'def runs(query="",limit=50):\n'
                                    '    # Never read detail, thread IDs, prompts, filenames, or tool '
                                    'arguments.\n'
                                    '    with store.db() as c:\n'
                                    '        records=c.execute("SELECT id,kind,status,created,updated FROM '
                                    'runs WHERE id LIKE ? ORDER BY created DESC LIMIT '
                                    '?",("%"+query+"%",limit)).fetchall()\n'
                                    '        result=[]\n'
                                    '        for r in records:\n'
                                    '            if not valid_id(r["id"]):continue\n'
                                    '            usage=c.execute("SELECT '
                                    'agent,input_tokens,output_tokens,estimated_usd,latency_ms FROM usage '
                                    'WHERE run_id=?",(r["id"],)).fetchall()\n'
                                    '            agents=sorted({name if name in AGENTS else "custom/other" '
                                    'for u in usage for name in u["agent"].split("+")})\n'
                                    '            counts={e:c.execute("SELECT COUNT(*) FROM audit WHERE '
                                    'run_id=? AND event=?",(r["id"],e)).fetchone()[0] for e in EVENTS}\n'
                                    '            result.append({"id":r["id"],"kind":r["kind"] if r["kind"] '
                                    'in KINDS else "other",\n'
                                    '                "status":r["status"] if r["status"] in STATUSES else '
                                    '"other","created":r["created"],\n'
                                    '                '
                                    '"duration_seconds":max(0,r["updated"]-r["created"]),"assistants":agents,\n'
                                    '                "model_latency_ms":sum(u["latency_ms"] or 0 for u in '
                                    'usage),\n'
                                    '                "actions":counts,**summarize(usage)})\n'
                                    '        return result\n'
                                    '\n'
                                    'def usage_history():\n'
                                    '    today=int(time.time())//86400*86400\n'
                                    '    start=today-30*86400\n'
                                    '    with store.db() as c:\n'
                                    '        rows=c.execute("SELECT '
                                    'stamp,input_tokens,output_tokens,estimated_usd FROM usage WHERE '
                                    'stamp>=? ORDER BY stamp",(start,)).fetchall()\n'
                                    '        first=c.execute("SELECT MIN(stamp) FROM usage").fetchone()[0]\n'
                                    '    days=[]\n'
                                    '    for stamp in range(start,today+1,86400):\n'
                                    '        observed=first is not None and stamp>=first//86400*86400\n'
                                    '        daily=summarize([r for r in rows if '
                                    'stamp<=r["stamp"]<stamp+86400])\n'
                                    '        if observed and not daily["calls"]:daily["known_usd"]=0\n'
                                    '        '
                                    'days.append({"date":datetime.fromtimestamp(stamp,timezone.utc).date().isoformat(),\n'
                                    '                     '
                                    '"observed":observed,"complete":stamp<today,**daily})\n'
                                    '    eligible=[d for d in days if d["observed"] and d["complete"]]\n'
                                    '    forecast=None\n'
                                    '    if len(eligible)>=7 and not any(d["unknown_calls"] for d in '
                                    'eligible):\n'
                                    '        values=[d["known_usd"] for d in eligible]\n'
                                    '        '
                                    'forecast={"days":len(values),"monthly_usd":round(sum(values)/len(values)*30,6),\n'
                                    '                  '
                                    '"low_usd":round(min(values)*30,6),"high_usd":round(max(values)*30,6)}\n'
                                    '    return {"days":days,"forecast":forecast,"total":summarize(rows)}\n'
                                    '\n'
                                    'def diagnostic_settings():\n'
                                    '    with store.db() as c:\n'
                                    '        schema(c)\n'
                                    '        return {"enabled":bool(c.execute("SELECT enabled FROM '
                                    'ui_diagnostics_settings WHERE id=1").fetchone()[0]),\n'
                                    '                "reports":[dict(r) for r in c.execute("SELECT '
                                    'source,count,last_seen FROM ui_diagnostics_reports ORDER BY source") if '
                                    'r["source"] in SOURCES]}\n'
                                    '\n'
                                    'def set_diagnostics(enabled):\n'
                                    '    with store.db() as c:\n'
                                    '        schema(c)\n'
                                    '        c.execute("UPDATE ui_diagnostics_settings SET enabled=? WHERE '
                                    'id=1",(int(enabled),))\n'
                                    '    return diagnostic_settings()\n'
                                    '\n'
                                    'def record_diagnostic(source):\n'
                                    '    if source not in SOURCES:return False\n'
                                    '    with store.db() as c:\n'
                                    '        schema(c)\n'
                                    '        if not c.execute("SELECT enabled FROM ui_diagnostics_settings '
                                    'WHERE id=1").fetchone()[0]:return False\n'
                                    '        c.execute("INSERT INTO ui_diagnostics_reports VALUES(?,1,?) ON '
                                    'CONFLICT(source) DO UPDATE SET '
                                    'count=count+1,last_seen=excluded.last_seen",(source,store.now()))\n'
                                    '    return True\n'
                                    '\n'
                                    'def clear_diagnostics():\n'
                                    '    with store.db() as c:\n'
                                    '        schema(c)\n'
                                    '        c.execute("DELETE FROM ui_diagnostics_reports")\n'
                                    '\n'
                                    'def mark(key):\n'
                                    '    if key not in ("startup","backup"):raise ValueError("Invalid '
                                    'marker")\n'
                                    '    with store.db() as c:\n'
                                    '        schema(c)\n'
                                    '        c.execute("INSERT INTO ui_system_state VALUES(?,?) ON '
                                    'CONFLICT(key) DO UPDATE SET stamp=excluded.stamp",(key,store.now()))\n'
                                    '\n'
                                    'def health():\n'
                                    '    with store.db() as c:\n'
                                    '        schema(c)\n'
                                    '        state={r["key"]:r["stamp"] for r in c.execute("SELECT key,stamp '
                                    'FROM ui_system_state") if r["key"] in ("startup","backup")}\n'
                                    '        interrupted=c.execute("SELECT COUNT(*) FROM runs WHERE '
                                    'status=\'interrupted\'").fetchone()[0]\n'
                                    '    return '
                                    '{"database":"reachable","last_startup":state.get("startup"),"last_backup":state.get("backup"),"interrupted_runs":interrupted}\n'
                                    '\n'
                                    'CASES = [\n'
                                    '    ("tasks","Create a task called Synthetic Alpha",["tasks"]),\n'
                                    '    ("calendar","Show my calendar",["calendar"]),\n'
                                    '    ("knowledge","Find a document about leave",["knowledge"]),\n'
                                    '    ("memory","Remember my preference",["memory"]),\n'
                                    '    ("email","Draft an email reply",["email"]),\n'
                                    '    ("multi","Calendar and tasks",["tasks","calendar"]),\n'
                                    '    ("general","Hello",["general"]),\n'
                                    '    ("blocked","Execute a shell command",[]),\n'
                                    ']\n'
                                    '\n'
                                    'def score(passed,total):\n'
                                    '    if not total:return '
                                    '{"passed":passed,"total":total,"rate":None,"wilson_95":None}\n'
                                    '    p=passed/total;z=1.96;den=1+z*z/total\n'
                                    '    center=(p+z*z/(2*total))/den\n'
                                    '    margin=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/den\n'
                                    '    return '
                                    '{"passed":passed,"total":total,"rate":p,"wilson_95":[max(0,center-margin),min(1,center+margin)]}\n'
                                    '\n'
                                    'def save_quality(report):\n'
                                    '    with store.db() as c:\n'
                                    '        schema(c)\n'
                                    '        c.execute("INSERT INTO ui_quality_runs '
                                    'VALUES(?,?,?)",(store.identifier(),store.now(),json.dumps(report)))\n'
                                    '    return report\n'
                                    '\n'
                                    'def evaluate_routing():\n'
                                    '    from app.operations.ui_routing import explain\n'
                                    '    results=[]\n'
                                    '    for category,question,expected in CASES:\n'
                                    '        eligible=explain(question)\n'
                                    '        passed=set(eligible["assistants"])==set(expected) and '
                                    'eligible["none_fits"]==(not expected)\n'
                                    '        results.append({"category":category,**score(int(passed),1)})\n'
                                    '    return '
                                    'save_quality({"kind":"routing","version":"synthetic-routing-v1","categories":results,\n'
                                    '        "overall":score(sum(r["passed"] for r in '
                                    'results),len(results))})\n'
                                    '\n'
                                    'PROMPTS={\n'
                                    '    "A":"Answer the question using only the supplied synthetic '
                                    'information. Return just the answer.",\n'
                                    '    "B":"Extract the exact answer from the supplied synthetic '
                                    'information. If it is missing return UNKNOWN. Output only the answer, '
                                    'without punctuation or explanation."\n'
                                    '}\n'
                                    'FACTS=[\n'
                                    '    ("tasks","Task priority is high. What is the priority?","high"),\n'
                                    '    ("calendar","The meeting is on Tuesday. Which day is the '
                                    'meeting?","Tuesday"),\n'
                                    '    ("knowledge","Allowance is 20 days. What is the allowance?","20 '
                                    'days"),\n'
                                    '    ("knowledge","The document lists a team name but no budget. What is '
                                    'the budget?","UNKNOWN"),\n'
                                    '    ("reminders","The reminder is at 09:00. What time is the '
                                    'reminder?","09:00"),\n'
                                    ']\n'
                                    '\n'
                                    'def compare_prompts(call):\n'
                                    '    # The callback receives only fixed synthetic data. The stored '
                                    'result is numerical.\n'
                                    '    versions=[]\n'
                                    '    per_case={}\n'
                                    '    for version,prompt in PROMPTS.items():\n'
                                    '        grouped={}; flags=[]; errors=0\n'
                                    '        for category,question,expected in FACTS:\n'
                                    '            group=grouped.setdefault(category,[0,0,0])\n'
                                    '            try:\n'
                                    '                answer=call(prompt,question)\n'
                                    '                passed=isinstance(answer,str) and '
                                    'answer.strip().casefold()==expected.casefold()\n'
                                    '                '
                                    'group[0]+=int(passed);group[1]+=1;flags.append(int(passed))\n'
                                    '            except Exception:\n'
                                    '                group[2]+=1;errors+=1;flags.append(None)\n'
                                    '        per_case[version]=flags\n'
                                    '        '
                                    'versions.append({"version":version,"categories":[{"category":k,**score(v[0],v[1]),"errors":v[2]} '
                                    'for k,v in grouped.items()],\n'
                                    '                         "overall":score(sum(v[0] for v in '
                                    'grouped.values()),sum(v[1] for v in '
                                    'grouped.values())),"errors":errors})\n'
                                    '    pairs=[(a,b) for a,b in zip(per_case["A"],per_case["B"]) if a is '
                                    'not None and b is not None]\n'
                                    '    return '
                                    'save_quality({"kind":"prompt_comparison","versions":versions,"matched":len(pairs),\n'
                                    '                         "difference":sum(b-a for a,b in '
                                    'pairs)/len(pairs) if pairs else None,\n'
                                    '                         "scope":"Fixed synthetic extraction prompts; '
                                    'not production prompt versions."})\n'
                                    '\n'
                                    'def quality_history():\n'
                                    '    with store.db() as c:\n'
                                    '        schema(c)\n'
                                    '        return [{"stamp":r["stamp"],**json.loads(r["report"])} for r in '
                                    'c.execute("SELECT stamp,report FROM ui_quality_runs ORDER BY stamp '
                                    'DESC,rowid DESC LIMIT 20")]\n'
                                    '\n'
                                    'from starlette.middleware.base import BaseHTTPMiddleware\n'
                                    '\n'
                                    'class DiagnosticMiddleware(BaseHTTPMiddleware):\n'
                                    '    async def dispatch(self,request,call_next):\n'
                                    '        try:\n'
                                    '            response=await call_next(request)\n'
                                    '        except Exception:\n'
                                    '            try:record_diagnostic("http_exception")\n'
                                    '            except Exception:pass\n'
                                    '            raise\n'
                                    '        if response.status_code>=500:\n'
                                    '            try:record_diagnostic("http_5xx")\n'
                                    '            except Exception:pass\n'
                                    '        return response\n',
 'app/operations/ui_shipping.py': '"""Serve only the frontend build, never the project or data '
                                  'directory."""\n'
                                  'from pathlib import Path\n'
                                  'import re\n'
                                  'from fastapi import HTTPException\n'
                                  'from starlette.responses import FileResponse\n'
                                  'from starlette.staticfiles import StaticFiles\n'
                                  '\n'
                                  'DIST=Path(__file__).resolve().parents[2]/"frontend"/"dist"\n'
                                  'PAGES={"","settings","tasks","notes","calendar","files","chat","jobs","reminders","briefing","uploads","models","usage","assistants","documents","index","ask","sources","quality","quality/retrieval","runs","runs/compare","memory","approvals","rules","audit","privacy","workflows","workflows/triggers","workflows/history","permissions","assistants/meeting","assistants/presentation","assistants/email","monitoring","health-status"}\n'
                                  'def is_page(path):\n'
                                  '    page=path.strip("/")\n'
                                  '    return page in PAGES or '
                                  'bool(re.fullmatch(r"(?:runs|sources)/[A-Za-z0-9_-]+|records/(?:tasks|notes|events|documents)/[A-Za-z0-9_-]+",page))\n'
                                  '\n'
                                  'def public_ui(path):\n'
                                  '    return (DIST/"index.html").is_file() and (is_page(path) or '
                                  'path.startswith(("/assets/","/Lumi_Assets/")))\n'
                                  '\n'
                                  'def index_or_none():\n'
                                  '    if (DIST/"index.html").is_file():\n'
                                  '        return '
                                  'FileResponse(DIST/"index.html",headers={"Cache-Control":"no-store"})\n'
                                  '    return None\n'
                                  '\n'
                                  'def install(app):\n'
                                  '    if (DIST/"index.html").is_file():\n'
                                  '        for folder in ("assets","Lumi_Assets"):\n'
                                  '            if (DIST/folder).is_dir():\n'
                                  '                '
                                  'app.mount("/"+folder,StaticFiles(directory=DIST/folder),name="lumi-"+folder)\n'
                                  '    @app.get("/{spa_path:path}",include_in_schema=False)\n'
                                  '    def spa(spa_path:str):\n'
                                  '        if is_page(spa_path) and (response:=index_or_none()) is not '
                                  'None:return response\n'
                                  '        raise HTTPException(404,"Not found")\n',
 'app/api/ui_monitoring.py': 'from fastapi import APIRouter, Query\n'
                             'from pydantic import BaseModel, ConfigDict\n'
                             'from app.operations import ui_monitoring as monitor\n'
                             'from typing import Literal\n'
                             '\n'
                             'router=APIRouter(prefix="/api/ui/monitoring",tags=["UI monitoring"])\n'
                             '\n'
                             '@router.get("/runs")\n'
                             'def '
                             'runs(q:str=Query("",pattern=r"^[0-9a-f-]*$",max_length=36),limit:int=Query(50,ge=1,le=100)):\n'
                             '    return monitor.runs(q,limit)\n'
                             '\n'
                             '@router.get("/usage")\n'
                             'def usage():\n'
                             '    return monitor.usage_history()\n'
                             '\n'
                             '@router.get("/quality")\n'
                             'def quality():\n'
                             '    return monitor.quality_history()\n'
                             '\n'
                             '@router.post("/quality/routing")\n'
                             'def evaluate():\n'
                             '    return monitor.evaluate_routing()\n'
                             '\n'
                             '@router.get("/health")\n'
                             'def health():\n'
                             '    return monitor.health()\n'
                             '\n'
                             'class Consent(BaseModel):\n'
                             '    model_config=ConfigDict(extra="forbid")\n'
                             '    enabled:bool\n'
                             '\n'
                             '@router.get("/diagnostics")\n'
                             'def diagnostics():\n'
                             '    return monitor.diagnostic_settings()\n'
                             '\n'
                             '@router.put("/diagnostics")\n'
                             'def consent(body:Consent):\n'
                             '    return monitor.set_diagnostics(body.enabled)\n'
                             '\n'
                             'class Diagnostic(BaseModel):\n'
                             '    model_config=ConfigDict(extra="forbid")\n'
                             '    source:Literal["browser_error"]\n'
                             '\n'
                             '@router.post("/diagnostics")\n'
                             'def report(body:Diagnostic):\n'
                             '    return {"recorded":monitor.record_diagnostic(body.source)}\n'
                             '\n'
                             '@router.delete("/diagnostics")\n'
                             'def clear():\n'
                             '    monitor.clear_diagnostics()\n'
                             '    return monitor.diagnostic_settings()\n',
 'frontend/tests/monitoring.spec.ts': "import {test,expect} from '@playwright/test';\n"
                                      "import AxeBuilder from '@axe-core/playwright';\n"
                                      "test('keyboard palette, safe monitoring, health and diagnostic "
                                      "consent',async({page})=>{\n"
                                      '  let enabled=false;\n'
                                      '  const '
                                      "headers={'access-control-allow-origin':'http://127.0.0.1:5173','access-control-allow-headers':'x-assistant-token,content-type','access-control-allow-methods':'GET,POST,PUT,DELETE,OPTIONS'};\n"
                                      "  await page.route('http://127.0.0.1:8000/**',async route=>{\n"
                                      '    const req=route.request(),path=new URL(req.url()).pathname;\n'
                                      "    if(req.method()==='OPTIONS')return "
                                      'route.fulfill({status:204,headers});\n'
                                      '    let json:unknown={};\n'
                                      '    '
                                      "if(path==='/api/ui/settings')json={settings:[],llm:{provider:'gemini',key_status:'configured'},precedence:[]};\n"
                                      "    else if(path==='/api/dashboard/overview')json={warnings:[]};\n"
                                      "    else if(path.endsWith('/notifications'))json=[];\n"
                                      "    else if(path.endsWith('/monitoring/runs'))json=[];\n"
                                      '    else '
                                      "if(path.endsWith('/monitoring/usage'))json={days:[],forecast:null,total:{calls:0,known_usd:null,unknown_calls:0,input_tokens:0,output_tokens:0}};\n"
                                      '    else '
                                      "if(path.endsWith('/monitoring/health'))json={database:'reachable',last_startup:1,last_backup:null,interrupted_runs:0};\n"
                                      "    else if(path.endsWith('/monitoring/diagnostics')){\n"
                                      "      if(req.method()==='PUT')enabled=req.postDataJSON().enabled;\n"
                                      '      json={enabled,reports:[]};\n'
                                      '    }\n'
                                      '    return route.fulfill({headers,json});\n'
                                      '  });\n'
                                      "  await page.goto('/monitoring');\n"
                                      "  await page.getByLabel('Access token').fill('test-token');\n"
                                      '  await '
                                      "page.getByRole('button',{name:'Connect',exact:true}).click();\n"
                                      "  await expect(page.getByRole('heading',{name:'Run "
                                      "monitoring'})).toBeVisible();\n"
                                      "  await page.keyboard.press('Control+k');\n"
                                      "  const dialog=page.getByRole('dialog');\n"
                                      '  await expect(dialog).toBeVisible();\n'
                                      "  await expect(dialog.getByLabel('Search commands')).toBeFocused();\n"
                                      "  await dialog.getByLabel('Search commands').fill('System health');\n"
                                      "  await page.keyboard.press('Enter');\n"
                                      "  await expect(page.getByRole('heading',{name:'System "
                                      "health',exact:true}).last()).toBeVisible();\n"
                                      "  await expect(page.getByLabel('Enable local crash "
                                      "diagnostics')).not.toBeChecked();\n"
                                      "  await page.getByLabel('Enable local crash diagnostics').check();\n"
                                      "  await expect(page.getByLabel('Enable local crash "
                                      "diagnostics')).toBeChecked();\n"
                                      "  await page.keyboard.press('Control+k');\n"
                                      "  await page.keyboard.press('Escape');\n"
                                      '  await expect(dialog).not.toBeVisible();\n'
                                      '  const axe=await new '
                                      "AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();\n"
                                      '  expect(axe.violations).toEqual([]);\n'
                                      '});\n',
 'frontend/docs/M10-shipping.md': '# Lumi frontend milestone 10 — Monitoring, quality and shipping\n'
                                  '\n'
                                  '## What / why / how\n'
                                  '\n'
                                  '- Monitoring: fetch bounded metadata-only run summaries from '
                                  'operations.db. No prompt, thread ID, tool args or response is returned. '
                                  'Detailed private run inspection remains in Runs.\n'
                                  '- Costs: usage table token counts and configured estimated USD, 30 days '
                                  'plus current UTC day. Unknown values are not zero; forecasts require at '
                                  'least seven observed complete days and known costs. The historical daily '
                                  'low/high range is a scenario, not a confidence interval. The hypothetical '
                                  'budget is not a spending constraint.\n'
                                  '- Quality: offline real routing tests, per-category pass rates and Wilson '
                                  'intervals. Existing retrieval evaluation remains under Quality → '
                                  'Retrieval evaluation and feedback. Optional comparison uses two fixed '
                                  'synthetic extraction prompts via the configured legacy gateway and budget '
                                  'policy, not actual production prompt revisions. It costs up to ten model '
                                  'calls; errors are reported separately. Results do not assert production '
                                  'quality.\n'
                                  '- System health: DB reachability, last successful startup/recovery '
                                  'initialization and backup timestamp; interrupted run count. Crash '
                                  'diagnostics off by default, local metadata only (category/count/latest '
                                  'timestamp). No external reporting. Browser error capture limited to '
                                  'connected opt-in session; not an OS crash reporter.\n'
                                  '- Shipping: existing FastAPI port 8000 serves built frontend assets and '
                                  'known SPA routes while keeping API token protection. API docs stay '
                                  'available. Dynamic routes are allowlisted. Token is still memory-only. '
                                  'Ctrl+K/Meta+K navigates to pages without executing actions. Native dialog '
                                  'handles focus and Escape; added route splitting and bundle size limits '
                                  '(400 KiB initial, 900 KiB total gzip).\n'
                                  '- Backup: offline SQLite snapshot of known DBs only, not files under '
                                  'workspace, keys, config or original attachments. Stop all writers. Copies '
                                  'contain private data and are outside active DB erasure; manually '
                                  'delete/protect old backups. No automatic restore. Verify a COMPLETE '
                                  'marker before manual recovery.\n'
                                  '\n'
                                  '## Install (PowerShell, project root)\n'
                                  'Apply after M9. Stop backend and frontend first. Back up or commit '
                                  'current source.\n'
                                  '    python apply_lumi_m10.py\n'
                                  '    python apply_lumi_m10.py --apply\n'
                                  '\n'
                                  'Copy your supplied Lumi_Assets to frontend/public/Lumi_Assets if not '
                                  'done. Keep tokens.css unchanged. No new Python/npm dependencies beyond '
                                  'previous milestones.\n'
                                  '    cd frontend\n'
                                  '    npm install\n'
                                  '    npx playwright install chromium\n'
                                  '    npm run test\n'
                                  '    npm run test:e2e\n'
                                  '    npm run build\n'
                                  '    cd ..\n'
                                  '    python -m pytest tests/test_ui_monitoring.py -q\n'
                                  '    python -m pytest -q\n'
                                  '\n'
                                  'Start complete application in one terminal:\n'
                                  '    python -m scripts.start_lumi --build\n'
                                  '\n'
                                  'Open http://127.0.0.1:8000. Get token from another terminal:\n'
                                  '    python -m scripts.assistant_cli token\n'
                                  '\n'
                                  'If already built, use python -m scripts.start_lumi. Dev mode remains two '
                                  'terminals (uvicorn app.main:app --reload and npm run dev). Stop dev '
                                  'processes before shipping.\n'
                                  '\n'
                                  '## Test checklist\n'
                                  '1. Connect with wrong then correct token; reload requires reconnecting.\n'
                                  '2. Ctrl+K, search Tasks, Enter, create and edit a test task; Notes '
                                  'conflict handling.\n'
                                  '3. Chat general, interrupt generation, reconnect; create task via '
                                  'assistant, approve or deny, resume; verify no duplicate.\n'
                                  '4. Calendar overlapping event, reminder due while server is running; '
                                  'inspect notification and read status.\n'
                                  '5. Index allowed nested files and ask a grounded question; verify '
                                  'citations and no fabricated answer when source absent.\n'
                                  '6. Workflow dry-run, approval, failed execution, history; reject '
                                  'unapproved writes.\n'
                                  '7. Monitoring ID search, model costs and tool counts; confirm no private '
                                  'payload; forecast unavailable if insufficient data.\n'
                                  '8. Quality → Run routing evaluation; review per-category failures; '
                                  'existing retrieval evaluation. Optional paid comparison: python -m '
                                  'scripts.compare_lumi_prompts --consent.\n'
                                  '9. Health → crash diagnostics initially off, opt in, review count, clear, '
                                  'turn off. Offline connection warning then reconnect.\n'
                                  '10. Stop server, run python -m scripts.backup_lumi, restart, check '
                                  'timestamp. Build, launch on port 8000, deep link /tasks and reload. API '
                                  'unauthenticated data request returns 401. Check light/dark, keyboard '
                                  'focus and reduced motion.\n'
                                  '11. npm run test:e2e runs provided mocked connection/notes and monitoring '
                                  'flows; manually verify the other integration flows above with live '
                                  'backend. Do not claim full coverage solely from mocks.\n'
                                  '\n'
                                  '## Git\n'
                                  'Review git status and git diff. Stage only intentional source files (app, '
                                  'scripts, tests, frontend/src, frontend/docs, frontend/scripts, '
                                  'frontend/tests, frontend/package.json and lockfile, plus installer if '
                                  'desired). Never commit .env, tokens, data, backups, .lumi_m10_backup, '
                                  'node_modules or dist.\n'
                                  '    git add app scripts tests frontend/src frontend/docs frontend/scripts '
                                  'frontend/tests frontend/package.json\n'
                                  '    git diff --cached --stat\n'
                                  '    git commit -m "Complete Lumi frontend M10 monitoring and shipping"\n'
                                  '    git push origin HEAD\n',
 'frontend/scripts/check-bundle.mjs': "import {readFileSync,readdirSync} from 'node:fs';\n"
                                      "import {join} from 'node:path';\n"
                                      "import {gzipSync} from 'node:zlib';\n"
                                      "const dir='dist/assets';\n"
                                      'const files=readdirSync(dir).filter(f=>/\\.(js|css)$/.test(f));\n'
                                      'const '
                                      'sizes=Object.fromEntries(files.map(f=>[f,gzipSync(readFileSync(join(dir,f))).length]));\n'
                                      "const index=readFileSync('dist/index.html','utf8');\n"
                                      "const initial=files.filter(f=>index.includes('/assets/'+f));\n"
                                      'const total=Object.values(sizes).reduce((a,b)=>a+b,0);\n'
                                      'const initialSize=initial.reduce((n,f)=>n+sizes[f],0);\n'
                                      "console.log('Gzip bundle: initial',Math.ceil(initialSize/1024),'KiB; "
                                      "total',Math.ceil(total/1024),'KiB');\n"
                                      "if(!initial.some(f=>f.endsWith('.js'))||initialSize>400*1024||total>900*1024)throw "
                                      "new Error('Bundle budget failed; inspect route chunks.');\n",
 'frontend/src/components/CommandPalette.scss': '.command-palette '
                                                '{width:min(520px,90vw);max-height:80vh;background:var(--bg-elevated);color:var(--text);border:1px '
                                                'solid '
                                                'var(--border);border-radius:var(--radius-xl);padding:var(--space-4);box-shadow:var(--shadow-4);}\n'
                                                '.command-palette::backdrop {background:rgba(0,0,0,.45);}\n'
                                                '.command-palette input '
                                                '{width:100%;margin-top:var(--space-1);}\n'
                                                '.command-list '
                                                '{display:grid;gap:var(--space-1);max-height:42vh;overflow:auto;margin:var(--space-3) '
                                                '0;}\n'
                                                '.command-list button {text-align:left;}\n'
                                                '.command-selected '
                                                '{background:var(--primary-soft);color:var(--primary-text);}\n'
                                                '.skip-link '
                                                '{position:fixed;left:var(--space-2);top:var(--space-2);transform:translateY(-200%);z-index:10;background:var(--bg-surface);padding:var(--space-2);}\n'
                                                '.skip-link:focus {transform:none;}\n',
 'frontend/src/components/CommandPalette.tsx': "import {useEffect,useRef,useState} from 'react';\n"
                                               "import {useNavigate} from 'react-router-dom';\n"
                                               "import './CommandPalette.scss';\n"
                                               'type Entry={label:string;path:string};\n'
                                               'export function '
                                               'CommandPalette({entries}:{entries:Entry[]}){\n'
                                               '  const dialog=useRef<HTMLDialogElement>(null);\n'
                                               '  const input=useRef<HTMLInputElement>(null);\n'
                                               '  const trigger=useRef<HTMLButtonElement>(null);\n'
                                               '  const origin=useRef<HTMLElement|null>(null);\n'
                                               '  const '
                                               "[search,setSearch]=useState(''),[selected,setSelected]=useState(0);\n"
                                               '  const navigate=useNavigate();\n'
                                               '  const '
                                               'matches=entries.filter(e=>e.label.toLowerCase().includes(search.trim().toLowerCase()));\n'
                                               '  function open(){\n'
                                               '    '
                                               "if(dialog.current?.open||document.querySelector('dialog[open]'))return;\n"
                                               '    origin.current=document.activeElement instanceof '
                                               'HTMLElement?document.activeElement:trigger.current;\n'
                                               '    '
                                               "setSearch('');setSelected(0);dialog.current?.showModal();input.current?.focus();\n"
                                               '  }\n'
                                               '  useEffect(()=>{const '
                                               "key=(e:KeyboardEvent)=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!e.altKey){e.preventDefault();open()}};window.addEventListener('keydown',key);return()=>window.removeEventListener('keydown',key)},[]);\n"
                                               '  function '
                                               'choose(entry:Entry){dialog.current?.close();navigate(entry.path);}\n'
                                               '  return <><button ref={trigger} type="button" '
                                               'onClick={open} aria-keyshortcuts="Control+K Meta+K">Commands '
                                               '<kbd>Ctrl K</kbd></button>\n'
                                               '    <dialog ref={dialog} className="command-palette" '
                                               'aria-labelledby="palette-title" '
                                               'onClose={()=>{(origin.current??trigger.current)?.focus()}}>\n'
                                               '      <h2 id="palette-title">Go to a page</h2><label '
                                               'htmlFor="palette-search">Search commands</label>\n'
                                               '      <input id="palette-search" ref={input} value={search} '
                                               'onChange={e=>{setSearch(e.target.value);setSelected(0)}} '
                                               'onKeyDown={e=>{\n'
                                               '        '
                                               "if(e.key==='ArrowDown'){e.preventDefault();setSelected(v=>Math.min(v+1,Math.max(0,matches.length-1)))}\n"
                                               '        '
                                               "if(e.key==='ArrowUp'){e.preventDefault();setSelected(v=>Math.max(0,v-1))}\n"
                                               '        '
                                               "if(e.key==='Enter'&&matches[selected]){e.preventDefault();choose(matches[selected])}\n"
                                               '      }}/>\n'
                                               '      <p role="status">{matches.length} matching '
                                               "pages{matches[selected]?' · Selected: "
                                               "'+matches[selected].label:''}</p>\n"
                                               '      <div '
                                               'className="command-list">{matches.map((entry,index)=><button '
                                               'type="button" key={entry.path} '
                                               "className={selected===index?'command-selected':''} "
                                               'onClick={()=>choose(entry)}>{entry.label}</button>)}</div>\n'
                                               '      <button type="button" '
                                               'onClick={()=>dialog.current?.close()}>Close</button>\n'
                                               '    </dialog></>\n'
                                               '}\n',
 'frontend/src/features/monitoring/monitoring.scss': '.monitor-grid {display:grid;gap:var(--space-4);}\n'
                                                     '.monitor-controls '
                                                     '{display:flex;flex-wrap:wrap;gap:var(--space-3);align-items:end;}\n'
                                                     '.monitor-controls label '
                                                     '{display:grid;gap:var(--space-1);min-width:220px;}\n'
                                                     '.monitor-table '
                                                     '{overflow:auto;max-width:100%;margin-top:var(--space-3);}\n'
                                                     '.monitor-table td,.monitor-table th '
                                                     '{padding:var(--space-2);text-align:left;vertical-align:top;border-bottom:1px '
                                                     'solid var(--border);}\n'
                                                     '.monitor-chart '
                                                     '{display:grid;gap:var(--space-1);max-height:360px;overflow:auto;padding:var(--space-2);}\n'
                                                     '.monitor-bar-row '
                                                     '{display:grid;grid-template-columns:130px '
                                                     'minmax(20px,1fr) '
                                                     '150px;align-items:center;gap:var(--space-2);font-size:13px;}\n'
                                                     '.monitor-bar '
                                                     '{background:var(--bg-sunken);height:12px;border-radius:var(--radius-sm);}\n'
                                                     '.monitor-bar span '
                                                     '{display:block;background:var(--primary);height:100%;border-radius:var(--radius-sm);}\n'
                                                     '.monitor-result {padding:var(--space-3) '
                                                     '0;border-top:1px solid var(--border);}\n'
                                                     '@media(max-width:640px){.monitor-bar-row{grid-template-columns:100px '
                                                     '1fr 100px;}}\n',
 'frontend/src/features/monitoring/useLocalDiagnostics.ts': "import {useEffect} from 'react';\n"
                                                            "import {session} from '../../api/session';\n"
                                                            'import {useDiagnosticsQuery} from '
                                                            "'./monitoringApi';\n"
                                                            '\n'
                                                            'export function useLocalDiagnostics(){\n'
                                                            '  const '
                                                            '{data}=useDiagnosticsQuery(undefined,{pollingInterval:15000});\n'
                                                            '  const enabled=data?.enabled===true;\n'
                                                            '  useEffect(()=>{\n'
                                                            '    if(!enabled)return;\n'
                                                            '    let last=0;\n'
                                                            '    const report=()=>{\n'
                                                            '      const s=session();\n'
                                                            '      if(!s||Date.now()-last<10000)return;\n'
                                                            '      last=Date.now();\n'
                                                            '      // Never inspect the error event or send '
                                                            'its contents.\n'
                                                            '      void '
                                                            "fetch(s.address+'/api/ui/monitoring/diagnostics',{method:'POST',\n"
                                                            '        '
                                                            "headers:{'Content-Type':'application/json','X-Assistant-Token':s.token},\n"
                                                            '        '
                                                            "credentials:'omit',redirect:'error',cache:'no-store',body:JSON.stringify({source:'browser_error'})}).catch(()=>{});\n"
                                                            '    };\n'
                                                            "    window.addEventListener('error',report);\n"
                                                            '    '
                                                            "window.addEventListener('unhandledrejection',report);\n"
                                                            '    '
                                                            "return()=>{window.removeEventListener('error',report);window.removeEventListener('unhandledrejection',report)};\n"
                                                            '  },[enabled]);\n'
                                                            '}\n',
 'frontend/src/features/monitoring/monitoringApi.ts': "import {api} from '../../api/api';\n"
                                                      'export type '
                                                      'Totals={calls:number;known_usd:number|null;unknown_calls:number;input_tokens:number;output_tokens:number};\n'
                                                      'export type '
                                                      'Run=Totals&{id:string;kind:string;status:string;created:number;duration_seconds:number;assistants:string[];model_latency_ms:number;actions:Record<string,number>};\n'
                                                      'export type '
                                                      'History={days:(Totals&{date:string;observed:boolean;complete:boolean})[];forecast:null|{days:number;monthly_usd:number;low_usd:number;high_usd:number};total:Totals};\n'
                                                      'export type '
                                                      'Score={passed:number;total:number;rate:number|null;wilson_95:number[]|null};\n'
                                                      'export type '
                                                      'Category=Score&{category:string;errors?:number};\n'
                                                      'export type '
                                                      "Quality={stamp:number;kind:'routing';version:string;overall:Score;categories:Category[]}|{stamp:number;kind:'prompt_comparison';versions:{version:string;overall:Score;categories:Category[];errors:number}[];matched:number;difference:number|null;scope:string};\n"
                                                      'export type '
                                                      'Health={database:string;last_startup:number|null;last_backup:number|null;interrupted_runs:number};\n'
                                                      'export type '
                                                      'Diagnostics={enabled:boolean;reports:{source:string;count:number;last_seen:number}[]};\n'
                                                      "const prefix='/api/ui/monitoring';\n"
                                                      'export const '
                                                      'monitoringApi=api.injectEndpoints({endpoints:b=>({\n'
                                                      '  '
                                                      "monitorRuns:b.query<Run[],string>({query:q=>prefix+'/runs?q='+encodeURIComponent(q)}),\n"
                                                      '  '
                                                      "monitorHistory:b.query<History,void>({query:()=>prefix+'/usage'}),\n"
                                                      '  '
                                                      "monitorQuality:b.query<Quality[],void>({query:()=>prefix+'/quality'}),\n"
                                                      '  '
                                                      "evaluateRouting:b.mutation<unknown,void>({query:()=>({url:prefix+'/quality/routing',method:'POST'})}),\n"
                                                      '  '
                                                      "monitorHealth:b.query<Health,void>({query:()=>prefix+'/health'}),\n"
                                                      '  '
                                                      "diagnostics:b.query<Diagnostics,void>({query:()=>prefix+'/diagnostics'}),\n"
                                                      '  '
                                                      "setDiagnostics:b.mutation<Diagnostics,boolean>({query:enabled=>({url:prefix+'/diagnostics',method:'PUT',body:{enabled}})}),\n"
                                                      '  '
                                                      "clearDiagnostics:b.mutation<Diagnostics,void>({query:()=>({url:prefix+'/diagnostics',method:'DELETE'})}),\n"
                                                      '})});\n'
                                                      'export const '
                                                      '{useMonitorRunsQuery,useMonitorHistoryQuery,useMonitorQualityQuery,useEvaluateRoutingMutation,useMonitorHealthQuery,useDiagnosticsQuery,useSetDiagnosticsMutation,useClearDiagnosticsMutation}=monitoringApi;\n',
 'frontend/src/features/monitoring/MonitoringPages.tsx': "import {useState} from 'react';\n"
                                                         "import {Link} from 'react-router-dom';\n"
                                                         "import {errorText} from '../../api/api';\n"
                                                         'import '
                                                         '{useMonitorRunsQuery,useMonitorHistoryQuery,useMonitorQualityQuery,useEvaluateRoutingMutation,useMonitorHealthQuery,useDiagnosticsQuery,useSetDiagnosticsMutation,useClearDiagnosticsMutation} '
                                                         "from './monitoringApi';\n"
                                                         'import type {Score,Category} from '
                                                         "'./monitoringApi';\n"
                                                         "import './monitoring.scss';\n"
                                                         '\n'
                                                         'const '
                                                         "money=(v:number|null|undefined)=>v==null?'Unavailable':'$'+v.toFixed(6);\n"
                                                         "const when=(v:number|null|undefined)=>v==null?'Not "
                                                         "recorded':new Date(v*1000).toLocaleString();\n"
                                                         'const '
                                                         "percent=(v:number|null)=>v==null?'Unavailable':(100*v).toFixed(1)+'%';\n"
                                                         '\n'
                                                         'export function MonitoringPage(){\n'
                                                         '  const '
                                                         "[input,setInput]=useState(''),[query,setQuery]=useState('');\n"
                                                         '  const '
                                                         'runs=useMonitorRunsQuery(query,{pollingInterval:15000});\n'
                                                         '  const '
                                                         'history=useMonitorHistoryQuery(undefined,{pollingInterval:30000});\n'
                                                         "  const [budget,setBudget]=useState('10');\n"
                                                         '  const h=history.data;\n'
                                                         '  const '
                                                         'max=Math.max(0.000001,...(h?.days.map(d=>d.known_usd??0)??[]));\n'
                                                         '  const '
                                                         "validBudget=budget.trim()!==''&&Number.isFinite(Number(budget))&&Number(budget)>=0;\n"
                                                         '  return <div className="monitor-grid">\n'
                                                         '    <section className="card"><h2>Run '
                                                         'monitoring</h2><p>Local operational metadata only. '
                                                         'No messages, tool arguments, filenames or response '
                                                         'contents.</p>\n'
                                                         '      <form className="monitor-controls" '
                                                         'onSubmit={e=>{e.preventDefault();setQuery(input.trim().toLowerCase())}}>\n'
                                                         '        <label>Search run ID<input value={input} '
                                                         'pattern="[0-9a-fA-F-]*" maxLength={36} '
                                                         'onChange={e=>setInput(e.target.value)}/></label><button>Search</button><button '
                                                         'type="button" '
                                                         "onClick={()=>{setInput('');setQuery('');void "
                                                         'runs.refetch()}}>Reset</button>\n'
                                                         '      </form>\n'
                                                         '      {runs.error?<p '
                                                         'role="alert">{errorText(runs.error)}</p>:runs.isLoading?<p '
                                                         'role="status">Loading '
                                                         'runs…</p>:!runs.data?.length?<p>No matching '
                                                         'runs.</p>:<div '
                                                         'className="monitor-table"><table><caption>Latest '
                                                         'matching runs (up to '
                                                         "50)</caption><thead><tr>{['Run ID','Type / "
                                                         "status','Assistants','Elapsed','Actions','Model "
                                                         "calls / cost'].map(x=><th key={x} "
                                                         'scope="col">{x}</th>)}</tr></thead><tbody>{runs.data.map(r=><tr '
                                                         'key={r.id}><td><code>{r.id}</code></td><td>{r.kind} '
                                                         "/ {r.status}</td><td>{r.assistants.join(', "
                                                         "')||'Not "
                                                         "recorded'}</td><td>{r.duration_seconds}s<br/>Model: "
                                                         "{r.model_latency_ms}ms</td><td>{r.actions['tool.succeeded']} "
                                                         "succeeded, {r.actions['tool.failed']} "
                                                         "failed<br/>{r.actions['approval.requested']} "
                                                         'approvals</td><td>{r.calls} / '
                                                         "{money(r.known_usd)}{r.unknown_calls>0&&' "
                                                         "(partial)'}</td></tr>)}</tbody></table></div>}\n"
                                                         '    </section>\n'
                                                         '    <section className="card"><h2>Usage '
                                                         'history</h2><p>Last 30 UTC days plus today. Costs '
                                                         'are configured estimates, not provider '
                                                         'invoices.</p>\n'
                                                         '      {history.error?<p '
                                                         'role="alert">{errorText(history.error)}</p>:!h?<p '
                                                         'role="status">Loading usage…</p>:<>\n'
                                                         '      <p><strong>{h.total.calls}</strong> model '
                                                         'calls · Known cost {money(h.total.known_usd)} · '
                                                         '{h.total.unknown_calls} calls with unknown '
                                                         'cost</p>\n'
                                                         '      <div '
                                                         'className="monitor-chart">{h.days.map(d=><div '
                                                         'className="monitor-bar-row" '
                                                         "key={d.date}><span>{d.date}{!d.complete?' "
                                                         '(today)\':\'\'}</span><div className="monitor-bar" '
                                                         'aria-hidden="true"><span '
                                                         "style={{width:100*(d.known_usd??0)/max+'%'}}/></div><span>{!d.observed?'No "
                                                         "history':money(d.known_usd)}{d.unknown_calls?' + "
                                                         "unknown':''}</span></div>)}</div>\n"
                                                         '      <h3>30-day forecast and budget what-if</h3>\n'
                                                         '      {h.forecast?<><p>Estimated '
                                                         '{money(h.forecast.monthly_usd)} over 30 days, '
                                                         'based on {h.forecast.days} complete historical '
                                                         'days.</p><p>Historical low–high daily-rate '
                                                         'scenario: {money(h.forecast.low_usd)} – '
                                                         '{money(h.forecast.high_usd)}. This is not a '
                                                         'statistical confidence '
                                                         'interval.</p><label>Hypothetical monthly budget '
                                                         '(USD)<input type="number" min="0" step="0.01" '
                                                         'value={budget} '
                                                         'onChange={e=>setBudget(e.target.value)}/></label>{validBudget&&<p '
                                                         'role="status">{money(Number(budget)-h.forecast.monthly_usd)} '
                                                         'estimated remaining (negative means over '
                                                         'budget).</p>}</>:<p>Forecast unavailable: requires '
                                                         'at least 7 complete historical days and no unknown '
                                                         'cost calls in that period.</p>}\n'
                                                         '      <p>Changing this example budget does not '
                                                         'change your actual spending limit. <Link '
                                                         'to="/rules">Manage actual limits</Link>.</p></>}\n'
                                                         '    </section>\n'
                                                         '  </div>\n'
                                                         '}\n'
                                                         'function Result({score}:{score:Score}){return '
                                                         '<>{score.passed}/{score.total} passed '
                                                         '({percent(score.rate)}){score.wilson_95&&<span> · '
                                                         'Wilson 95%: '
                                                         '{percent(score.wilson_95[0])}–{percent(score.wilson_95[1])}</span>}</>}\n'
                                                         'function '
                                                         'Scores({categories}:{categories:Category[]}){return '
                                                         '<ul>{categories.map(c=><li '
                                                         'key={c.category}>{c.category}: <Result '
                                                         "score={c}/>{c.errors? ' · '+c.errors+' "
                                                         "unavailable':''}</li>)}</ul>}\n"
                                                         'export function QualityDashboard(){\n'
                                                         '  const results=useMonitorQualityQuery();const '
                                                         '[evaluate,state]=useEvaluateRoutingMutation();\n'
                                                         '  return <div className="monitor-grid"><section '
                                                         'className="card"><h2>Assistant quality</h2><p>Run '
                                                         'actual local routing tests against fixed synthetic '
                                                         'requests. No provider calls.</p>\n'
                                                         '    <button disabled={state.isLoading} '
                                                         'onClick={async()=>{try{await '
                                                         'evaluate().unwrap();await '
                                                         'results.refetch()}catch{/* shown below '
                                                         "*/}}}>{state.isLoading?'Evaluating…':'Run routing "
                                                         "evaluation'}</button>\n"
                                                         '    {state.error&&<p '
                                                         'role="alert">{errorText(state.error)}</p>}{results.error&&<p '
                                                         'role="alert">{errorText(results.error)}</p>}\n'
                                                         '    <p><Link to="/quality/retrieval">Retrieval '
                                                         'evaluation and feedback</Link></p>\n'
                                                         '    <h3>Evaluation '
                                                         'history</h3>{results.isLoading?<p '
                                                         'role="status">Loading…</p>:!results.data?.length?<p>No '
                                                         'evaluation recorded '
                                                         'yet.</p>:results.data.map((r,i)=><article '
                                                         'className="monitor-result" '
                                                         "key={r.stamp+'-'+i}><h3>{r.kind==='routing'?'Routing "
                                                         "evaluation':'Synthetic prompt comparison'} — "
                                                         "{when(r.stamp)}</h3>{r.kind==='routing'?<><Result "
                                                         'score={r.overall}/><Scores '
                                                         'categories={r.categories}/></>:<><p>{r.scope} '
                                                         'Matched cases: {r.matched}; difference B − A: '
                                                         '{percent(r.difference)}.</p>{r.versions.map(v=><div '
                                                         'key={v.version}><h4>Prompt {v.version}</h4><Result '
                                                         'score={v.overall}/> · {v.errors} '
                                                         'unavailable<Scores '
                                                         'categories={v.categories}/></div>)}</>}</article>)}\n'
                                                         '    <p>Small synthetic samples are descriptive, '
                                                         'not proof of general quality. Optional model '
                                                         'comparison: <code>python -m '
                                                         'scripts.compare_lumi_prompts --consent</code> '
                                                         '(paid API calls, fixed synthetic content '
                                                         'only).</p></section></div>\n'
                                                         '}\n'
                                                         'export function SystemHealth(){\n'
                                                         '  const '
                                                         'health=useMonitorHealthQuery(undefined,{pollingInterval:15000});const '
                                                         'diagnostic=useDiagnosticsQuery();\n'
                                                         '  const '
                                                         '[setConsent,change]=useSetDiagnosticsMutation();const '
                                                         '[clear,clearing]=useClearDiagnosticsMutation();\n'
                                                         '  return <div className="monitor-grid"><section '
                                                         'className="card"><h2>System '
                                                         'health</h2>{health.error?<p '
                                                         'role="alert">{errorText(health.error)}</p>:!health.data?<p '
                                                         'role="status">Checking…</p>:<dl><dt>Database</dt><dd>{health.data.database}</dd><dt>Last '
                                                         'successful startup / recovery '
                                                         'initialization</dt><dd>{when(health.data.last_startup)}</dd><dt>Last '
                                                         'successful database '
                                                         'backup</dt><dd>{when(health.data.last_backup)}</dd><dt>Recorded '
                                                         'interrupted '
                                                         'runs</dt><dd>{health.data.interrupted_runs}</dd></dl>}\n'
                                                         '    <p>Stop the server and other writers before '
                                                         'running <code>python -m '
                                                         'scripts.backup_lumi</code>. Backups contain '
                                                         'private databases and require manual protection '
                                                         'and deletion.</p></section>\n'
                                                         '    <section className="card"><h2>Local crash '
                                                         'diagnostics</h2><p>Disabled by default. No '
                                                         'external crash reporting. Preview: only a fixed '
                                                         'error category, event count and latest timestamp. '
                                                         'No stack traces, messages, identity or file '
                                                         'paths.</p>\n'
                                                         '    {diagnostic.error?<p '
                                                         'role="alert">{errorText(diagnostic.error)}</p>:!diagnostic.data?<p '
                                                         'role="status">Loading consent…</p>:<>\n'
                                                         '    <label><input type="checkbox" '
                                                         'checked={diagnostic.data.enabled} '
                                                         'disabled={change.isLoading} onChange={async '
                                                         'e=>{try{await '
                                                         'setConsent(e.target.checked).unwrap();await '
                                                         'diagnostic.refetch()}catch{/* shown below */}}}/> '
                                                         'Enable local crash diagnostics</label>\n'
                                                         '    <ul>{diagnostic.data.reports.map(r=><li '
                                                         'key={r.source}>{r.source}: {r.count} · '
                                                         '{when(r.last_seen)}</li>)}</ul>{!diagnostic.data.reports.length&&<p>No '
                                                         'recorded errors.</p>}\n'
                                                         '    <button disabled={clearing.isLoading} '
                                                         'onClick={async()=>{try{await '
                                                         'clear().unwrap();await '
                                                         'diagnostic.refetch()}catch{/* shown below '
                                                         '*/}}}>Clear local diagnostic reports</button></>}\n'
                                                         '    {(change.error||clearing.error)&&<p '
                                                         'role="alert">{errorText(change.error||clearing.error)}</p>}\n'
                                                         '    </section></div>\n'
                                                         '}\n'}

PATCHES = {'app/main.py': [('from app.operations import store',
                  'from app.operations import store, ui_monitoring, ui_shipping\n'
                  'from app.api.ui_monitoring import router as ui_monitoring_router'),
                 ('                    yield',
                  '                    ui_monitoring.mark("startup")\n                    yield'),
                 ('app.add_middleware(LocalAccessMiddleware)',
                  'app.add_middleware(ui_monitoring.DiagnosticMiddleware)\n'
                  'app.add_middleware(LocalAccessMiddleware)'),
                 ('ui_operations_router, ui_models_router,\n',
                  'ui_operations_router, ui_models_router, ui_monitoring_router,\n'),
                 ('    return {"message": "Local Desktop Assistant", "milestone": 10, "profile": '
                  '"essential"}',
                  '    response = ui_shipping.index_or_none()\n'
                  '    if response is not None:\n'
                  '        return response\n'
                  '    return {"message": "Local Desktop Assistant", "milestone": 10, "profile": '
                  '"essential"}'),
                 ('\ndef main():', '\nui_shipping.install(app)\n\ndef main():')],
 'app/operations/access.py': [('from app.core.config import config',
                               'from app.core.config import config\n'
                               'from app.operations.ui_shipping import public_ui'),
                              ('ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]',
                               'ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", '
                               '"http://localhost:8000", "http://127.0.0.1:8000"]'),
                              ('        if not good_token(request.headers.get("x-assistant-token")):',
                               '        if request.method in ("GET", "HEAD") and '
                               'public_ui(request.url.path):\n'
                               '            return await call_next(request)\n'
                               '        if not good_token(request.headers.get("x-assistant-token")):')],
 'app/operations/ui_data.py': [('"ui_plugins","ui_tool_switches"}',
                                '"ui_plugins","ui_tool_switches","ui_diagnostics_settings","ui_diagnostics_reports","ui_system_state","ui_quality_runs"}')],
 'frontend/src/App.tsx': [("import {useEffect,useState} from 'react';",
                           "import {lazy,Suspense,useEffect,useState} from 'react';"),
                          ("import {CalendarPage} from './features/calendar/CalendarPage';",
                           'const '
                           "CalendarPage=lazy(()=>import('./features/calendar/CalendarPage').then(m=>({default:m.CalendarPage})));"),
                          ("import {FilesPage} from './features/files/FilesPage';",
                           'const '
                           "FilesPage=lazy(()=>import('./features/files/FilesPage').then(m=>({default:m.FilesPage})));"),
                          ("import {JobsPage} from './features/operations/JobsPage';",
                           'const '
                           "JobsPage=lazy(()=>import('./features/operations/JobsPage').then(m=>({default:m.JobsPage})));"),
                          ("import {RemindersPage} from './features/operations/RemindersPage';",
                           'const '
                           "RemindersPage=lazy(()=>import('./features/operations/RemindersPage').then(m=>({default:m.RemindersPage})));"),
                          ("import {UploadsPage} from './features/operations/UploadsPage';",
                           'const '
                           "UploadsPage=lazy(()=>import('./features/operations/UploadsPage').then(m=>({default:m.UploadsPage})));"),
                          ('import {ModelsPage,UsagePage,AssistantsPage,LinkedRecord} from '
                           "'./features/models/ModelPages';",
                           'const '
                           "ModelsPage=lazy(()=>import('./features/models/ModelPages').then(m=>({default:m.ModelsPage})));\n"
                           'const '
                           "UsagePage=lazy(()=>import('./features/models/ModelPages').then(m=>({default:m.UsagePage})));\n"
                           'const '
                           "AssistantsPage=lazy(()=>import('./features/models/ModelPages').then(m=>({default:m.AssistantsPage})));\n"
                           'const '
                           "LinkedRecord=lazy(()=>import('./features/models/ModelPages').then(m=>({default:m.LinkedRecord})));"),
                          ('import {DocumentsPage,IndexPage,AskPage,SourcesPage,QualityPage} from '
                           "'./features/knowledge/KnowledgePages';",
                           'const '
                           "DocumentsPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.DocumentsPage})));\n"
                           'const '
                           "IndexPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.IndexPage})));\n"
                           'const '
                           "AskPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.AskPage})));\n"
                           'const '
                           "SourcesPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.SourcesPage})));\n"
                           'const '
                           "QualityPage=lazy(()=>import('./features/knowledge/KnowledgePages').then(m=>({default:m.QualityPage})));"),
                          ("import {ArtifactPage} from './features/assistants/ArtifactPages';",
                           'const '
                           "ArtifactPage=lazy(()=>import('./features/assistants/ArtifactPages').then(m=>({default:m.ArtifactPage})));"),
                          ("import {RunsPage,RunPage,ComparePage} from './features/assistants/RunPages';",
                           'const '
                           "RunsPage=lazy(()=>import('./features/assistants/RunPages').then(m=>({default:m.RunsPage})));\n"
                           'const '
                           "RunPage=lazy(()=>import('./features/assistants/RunPages').then(m=>({default:m.RunPage})));\n"
                           'const '
                           "ComparePage=lazy(()=>import('./features/assistants/RunPages').then(m=>({default:m.ComparePage})));"),
                          ("import {MemoryPage} from './features/assistants/MemoryPage';",
                           'const '
                           "MemoryPage=lazy(()=>import('./features/assistants/MemoryPage').then(m=>({default:m.MemoryPage})));"),
                          ("import {ApprovalsPage} from './features/trust/ApprovalsPage';",
                           'const '
                           "ApprovalsPage=lazy(()=>import('./features/trust/ApprovalsPage').then(m=>({default:m.ApprovalsPage})));"),
                          ("import {RulesPage} from './features/trust/RulesPage';",
                           'const '
                           "RulesPage=lazy(()=>import('./features/trust/RulesPage').then(m=>({default:m.RulesPage})));"),
                          ("import {AuditPage} from './features/trust/AuditPage';",
                           'const '
                           "AuditPage=lazy(()=>import('./features/trust/AuditPage').then(m=>({default:m.AuditPage})));"),
                          ("import {PrivacyPage} from './features/trust/PrivacyPage';",
                           'const '
                           "PrivacyPage=lazy(()=>import('./features/trust/PrivacyPage').then(m=>({default:m.PrivacyPage})));"),
                          ('import {WorkflowsPage,WorkflowHistory,TriggersPage} from '
                           "'./features/workflows/WorkflowPages';",
                           'const '
                           "WorkflowsPage=lazy(()=>import('./features/workflows/WorkflowPages').then(m=>({default:m.WorkflowsPage})));\n"
                           'const '
                           "WorkflowHistory=lazy(()=>import('./features/workflows/WorkflowPages').then(m=>({default:m.WorkflowHistory})));\n"
                           'const '
                           "TriggersPage=lazy(()=>import('./features/workflows/WorkflowPages').then(m=>({default:m.TriggersPage})));"),
                          ("import {PermissionsPage} from './features/workflows/PermissionsPage';",
                           'const '
                           "PermissionsPage=lazy(()=>import('./features/workflows/PermissionsPage').then(m=>({default:m.PermissionsPage})));"),
                          ('export default function App(){',
                           'const '
                           "MonitoringPage=lazy(()=>import('./features/monitoring/MonitoringPages').then(m=>({default:m.MonitoringPage})));\n"
                           'const '
                           "QualityDashboard=lazy(()=>import('./features/monitoring/MonitoringPages').then(m=>({default:m.QualityDashboard})));\n"
                           'const '
                           "SystemHealth=lazy(()=>import('./features/monitoring/MonitoringPages').then(m=>({default:m.SystemHealth})));\n"
                           'export default function App(){'),
                          ('return <Routes>',
                           'return <Suspense fallback={<p role="status">Loading page…</p>}><Routes>'),
                          ('<Route path="quality" element={<QualityPage/>}/>',
                           '<Route path="quality" element={<QualityDashboard/>}/><Route '
                           'path="quality/retrieval" element={<QualityPage/>}/><Route path="monitoring" '
                           'element={<MonitoringPage/>}/><Route path="health-status" '
                           'element={<SystemHealth/>}/>'),
                          ("'/workflows','/permissions'].includes",
                           "'/workflows','/permissions','/monitoring','/health-status'].includes"),
                          ('</Route></Routes>;', '</Route></Routes></Suspense>;')],
 'frontend/src/components/Shell.tsx': [("import {useState} from 'react';",
                                        "import {useEffect,useState} from 'react';\n"
                                        "import {CommandPalette} from './CommandPalette';\n"
                                        'import {useLocalDiagnostics} from '
                                        "'../features/monitoring/useLocalDiagnostics';"),
                                       ("['System',[['Usage & Cost'",
                                        "['System',[['Monitoring','/monitoring','chart-line'],['System "
                                        "health','/health-status','settings'],['Usage & Cost'"),
                                       ('  const {pathname}=useLocation(); const navigate=useNavigate();',
                                        '  const {pathname}=useLocation(); const navigate=useNavigate();\n'
                                        '  useLocalDiagnostics();'),
                                       ('  const status=error?',
                                        "  useEffect(()=>{document.title=title+' — Lumi'},[title]);\n"
                                        '  const status=error?'),
                                       ('  return <div className={styles.shell}>',
                                        '  return <div className={styles.shell}>\n'
                                        '    <a className="skip-link" href="#main-content">Skip to main '
                                        'content</a>'),
                                       ('<button onClick={()=>void refetch()}',
                                        '<CommandPalette '
                                        'entries={[{label:"Overview",path:"/"},...links.map(([label,path])=>({label,path})),{label:"Retrieval '
                                        'evaluation",path:"/quality/retrieval"},{label:"Workflow '
                                        'history",path:"/workflows/history"},{label:"Workflow '
                                        'triggers",path:"/workflows/triggers"}]}/>\n'
                                        '        <button onClick={()=>void refetch()}'),
                                       ('<main className={styles.content}>',
                                        '<main id="main-content" tabIndex={-1} className={styles.content}>')],
 'frontend/src/styles/global.scss': [('button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible',
                                      'button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible,[tabindex]:focus-visible')],
 'frontend/package.json': [('"build": "tsc --noEmit && vite build"',
                            '"build": "tsc --noEmit && vite build && node scripts/check-bundle.mjs"')],
 'frontend/README.md': [('# Lumi — frontend milestone 1',
                         '# Lumi — Local Desktop Assistant (frontend M1–M10)'),
                        ('Later screens are explicitly marked unavailable until their milestone.',
                         'See [M10 shipping guide](docs/M10-shipping.md) for the production launcher, '
                         'testing, monitoring, quality and backup instructions. Run `python -m '
                         'scripts.start_lumi --build` from the backend root after installing frontend '
                         'dependencies.')]}
def safe(root, rel):
    p=root/rel
    if p.is_symlink() or any(x.is_symlink() for x in p.parents if x!=root):
        raise ValueError("Symbolic links not supported: "+rel)
    return p

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",default=".")
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    root=Path(args.root).resolve()
    required=['app/main.py', 'app/api/ui_workflows.py', 'app/operations/ui_workflows.py', 'frontend/src/App.tsx', 'frontend/src/features/workflows/WorkflowPages.tsx']
    if not all((root/n).is_file() for n in required):
        parser.error("Install Lumi milestone 9 first.")
    planned={}
    try:
        for name,content in FILES.items():
            p=safe(root,name)
            if p.exists():
                if not p.is_file() or p.read_text(encoding="utf-8")!=content:
                    raise ValueError("Conflicting file: "+name+"; no files written.")
                print("UNCHANGED",name)
            else:
                planned[p]=content
                print("NEW",name)
        for name,hunks in PATCHES.items():
            p=safe(root,name)
            current=p.read_text(encoding="utf-8")
            updated=current
            for before,after in hunks:
                if after in updated:continue
                if updated.count(before)!=1:
                    raise ValueError("Could not uniquely patch "+name+"; no files written. Share the file.")
                updated=updated.replace(before,after,1)
            if updated!=current:
                planned[p]=updated
                print("PATCH",name)
            else: print("UNCHANGED",name)
        backup_root=safe(root,".lumi_m10_backup")
        if backup_root.exists() and not backup_root.is_dir():
            raise ValueError("Invalid backup directory")
    except (ValueError,OSError) as e:
        parser.error(str(e))
    if not args.apply:
        print("Preview only. Use --apply to install.")
        return
    backup=backup_root/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    for p in planned:
        if p.exists():
            destination=backup/p.relative_to(root)
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(p,destination)
    for p,content in planned.items():
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content,encoding="utf-8")
    print("Installed",len(planned),"files.")
    if backup.exists():print("Original sources backed up to",backup)
    print("Read frontend/docs/M10-shipping.md. No new dependencies.")
if __name__=="__main__":main()
