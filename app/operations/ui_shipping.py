"""Serve only the frontend build, never the project or data directory."""
from pathlib import Path
import re
from fastapi import HTTPException
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

DIST=Path(__file__).resolve().parents[2]/"frontend"/"dist"
PAGES={"","settings","tasks","notes","calendar","files","chat","jobs","reminders","briefing","uploads","models","usage","assistants","documents","index","ask","sources","quality","quality/retrieval","runs","runs/compare","memory","approvals","rules","audit","privacy","workflows","workflows/triggers","workflows/history","permissions","assistants/meeting","assistants/presentation","assistants/email","monitoring","health-status"}
def is_page(path):
    page=path.strip("/")
    return page in PAGES or bool(re.fullmatch(r"(?:runs|sources)/[A-Za-z0-9_-]+|records/(?:tasks|notes|events|documents)/[A-Za-z0-9_-]+",page))

def public_ui(path):
    return (DIST/"index.html").is_file() and (is_page(path) or path.startswith(("/assets/","/Lumi_Assets/")))

def index_or_none():
    if (DIST/"index.html").is_file():
        return FileResponse(DIST/"index.html",headers={"Cache-Control":"no-store"})
    return None

def install(app):
    if (DIST/"index.html").is_file():
        for folder in ("assets","Lumi_Assets"):
            if (DIST/folder).is_dir():
                app.mount("/"+folder,StaticFiles(directory=DIST/folder),name="lumi-"+folder)
    @app.get("/{spa_path:path}",include_in_schema=False)
    def spa(spa_path:str):
        if is_page(spa_path) and (response:=index_or_none()) is not None:return response
        raise HTTPException(404,"Not found")
