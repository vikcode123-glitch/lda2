import json
from types import SimpleNamespace
from pathlib import Path
import time
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.operations import store,ui_monitoring as monitor,ui_shipping,access
from app.api.ui_monitoring import router

@pytest.fixture(autouse=True)
def local(tmp_path,monkeypatch):
    monkeypatch.setattr(store,"config",SimpleNamespace(settings=SimpleNamespace(data_dir=tmp_path)))
    monkeypatch.setattr(access,"config",SimpleNamespace(settings=SimpleNamespace(data_dir=tmp_path)))
    monkeypatch.delenv("ASSISTANT_API_TOKEN",raising=False)

def test_monitor_no_private_content():
    run=store.new_run("chat","private-thread",{"prompt":"PRIVATE"})
    store.record("tool.succeeded",run,{"args":"SECRET"})
    with store.db() as c:
        c.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?)",(store.identifier(),run,"SECRET_AGENT",store.now(),12,5,.002,10,"completed"))
    rows=monitor.runs(run[:8])
    assert len(rows)==1 and rows[0]["actions"]["tool.succeeded"]==1
    assert rows[0]["known_usd"]==.002
    assert "SECRET" not in json.dumps(rows) and "PRIVATE" not in json.dumps(rows)
    assert rows[0]["assistants"]==["custom/other"]

def test_cost_forecast_and_unknown():
    first=(store.now()//86400-10)*86400+1
    with store.db() as c:
        for i in range(10):
            c.execute("INSERT INTO usage VALUES(?,?,?,?,?,?,?,?,?)",(store.identifier(),"x","general",first+i*86400,10,10,.1,10,"completed"))
    assert monitor.usage_history()["forecast"]["monthly_usd"]==3
    with store.db() as c:
        c.execute("UPDATE usage SET estimated_usd=NULL WHERE stamp=?",(first+86400,))
    assert monitor.usage_history()["forecast"] is None

def test_diagnostic_consent():
    assert not monitor.diagnostic_settings()["enabled"]
    assert not monitor.record_diagnostic("browser_error")
    monitor.set_diagnostics(True)
    assert monitor.record_diagnostic("browser_error")
    assert not monitor.record_diagnostic("secret")
    assert monitor.diagnostic_settings()["reports"][0]["count"]==1
    monitor.set_diagnostics(False)
    assert not monitor.record_diagnostic("browser_error")
    monitor.clear_diagnostics()
    assert monitor.diagnostic_settings()["reports"]==[]

def test_quality_comparison_no_raw_text():
    report=monitor.compare_prompts(lambda prompt,q: "high" if "priority" in q else "wrong")
    assert report["matched"]==5 and report["difference"]==0
    assert report["versions"][0]["overall"]["passed"]==1
    assert "Task priority" not in json.dumps(monitor.quality_history())

def test_shipping_and_auth(tmp_path,monkeypatch):
    dist=tmp_path/"dist"
    dist.mkdir();(dist/"index.html").write_text("Lumi SPA")
    (dist/"assets").mkdir();(dist/"assets/example.js").write_text("/* bundle */")
    monkeypatch.setattr(ui_shipping,"DIST",dist)
    app=FastAPI()
    app.add_middleware(access.LocalAccessMiddleware)
    app.include_router(router)
    ui_shipping.install(app)
    client=TestClient(app)
    assert client.get("/tasks").text=="Lumi SPA"
    assert client.get("/assets/example.js").status_code==200
    assert client.get("/api/ui/monitoring/health").status_code==401
    assert client.get("/data/api_token").status_code==401
    headers={"X-Assistant-Token":access.local_token()}
    assert client.get("/api/does-not-exist",headers=headers).status_code==404
    assert client.get("/api/ui/monitoring/health",headers=headers).json()["database"]=="reachable"
    assert client.post("/api/ui/monitoring/diagnostics",headers=headers,json={"source":"browser_error","message":"private"}).status_code==422

def test_real_routing():
    report=monitor.evaluate_routing()
    assert report["overall"]["total"]==8
    assert report["overall"]["passed"]==8
