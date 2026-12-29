"""Explain routing and enforce local tool switches and scoped read-only plugins."""
import json
import re
from app.operations import store, supervisor

FILE_TOOLS={"list_workspace_files","read_workspace_file"}

def schema(c):
    c.execute("CREATE TABLE IF NOT EXISTS ui_tool_switches(tool TEXT PRIMARY KEY, enabled INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS ui_plugins(name TEXT PRIMARY KEY, folder TEXT NOT NULL, enabled INTEGER NOT NULL)")

def disabled(tool):
    with store.db() as c:
        schema(c)
        row=c.execute("SELECT enabled FROM ui_tool_switches WHERE tool=?",(tool,)).fetchone()
        return bool(row and not row[0])

def list_plugins():
    with store.db() as c:
        schema(c)
        return [dict(r) for r in c.execute("SELECT * FROM ui_plugins ORDER BY name")]

def get_plugin(name):
    return next((p for p in list_plugins() if p["name"]==name),None)

def plugin_scope(actor,tool,args):
    from app.api import ui_files
    for name in actor.split("+"):
        plugin=get_plugin(name)
        if not plugin:
            if name.startswith("plugin-"):return "Unknown local plugin"
            continue
        if not plugin["enabled"] or tool not in FILE_TOOLS:return "Plugin disabled or outside tool scope"
        try:
            with ui_files.LOCK:
                rules=ui_files.read_rules()
                root=ui_files.allowed(plugin["folder"],rules)
                path=ui_files.allowed(args.get("path",""),rules)
                if not root.is_dir() or not path.is_relative_to(root):return "Outside plugin folder"
        except Exception:return "Plugin folder permission denied"
    return ""

def plugin_agents():
    return {p["name"]:set(FILE_TOOLS) if p["enabled"] else set() for p in list_plugins()}

def save_plugin(name,folder,enabled):
    from app.api import ui_files
    from app.operations import ui_safety
    if not re.fullmatch(r"plugin-[a-z][a-z0-9-]{1,30}",name):raise ValueError("Use plugin- followed by a lowercase name")
    with ui_safety.LOCK,ui_files.LOCK:
        p=ui_files.allowed(folder,ui_files.read_rules())
        if not p.is_dir():raise ValueError("Plugin folder must exist")
        with store.db() as c:
            schema(c)
            c.execute("INSERT OR REPLACE INTO ui_plugins VALUES(?,?,?)",(name,str(p),int(enabled)))
    store.record("plugin.updated",detail={"plugin":name,"enabled":enabled})
    return get_plugin(name)

def switch(tool,enabled):
    from app.operations import policy,ui_safety
    if tool not in policy.get_tools() or tool in ui_safety.FORBIDDEN:raise ValueError("Unknown or prohibited tool")
    with ui_safety.LOCK:
        with store.db() as c:
            schema(c);c.execute("INSERT OR REPLACE INTO ui_tool_switches VALUES(?,?)",(tool,int(enabled)))
    store.record("tool.switch",detail={"tool":tool,"enabled":enabled})
    return inventory()

def inventory():
    from app.operations import policy
    tools=policy.get_tools()
    return {"assistants":[{"name":a,"tools":[{"name":t,"decision":policy.decision(t,a)} for t in sorted(ts)]} for a,ts in supervisor.agent_map().items()],
      "tools":[{"name":name,"enabled":not disabled(name),"decision":policy.decision(name),"schema":tool.get_input_schema().model_json_schema()} for name,tool in sorted(tools.items())],
      "plugins":list_plugins()}

def explain(message,chosen=None):
    choices=supervisor.agent_map()
    if chosen and chosen!="auto":
        if any(n not in choices for n in chosen.split("+")):raise ValueError("Unknown assistant")
        return {"assistants":chosen.split("+"),"reason":"You selected this assistant.", "none_fits":False}
    with store.db() as c:
        row=c.execute("SELECT agent FROM feedback WHERE query=?",(supervisor.normalize(message),)).fetchone()
    if row and row["agent"] in choices:
        return {"assistants":[row["agent"]],"reason":"Saved correction for this exact request.","none_fits":False}
    if re.search(r"\b(send|forward)\b.{0,40}\b(email|mail)\b|\b(execute|run)\b.{0,30}\b(shell|terminal|command)\b",message,re.I):
        return {"assistants":[],"reason":"No permitted sending or shell-execution tool is available. You can ask for a draft or explanation instead.","none_fits":True}
    found=[name for name,pat in supervisor.KEYWORDS.items() if re.search(pat,message,re.I)]
    return {"assistants":found or ["general"],"reason":("Matched request keywords for "+", ".join(found)+".") if found else "No specialist keyword matched; general conversation is the fallback.","none_fits":False}
