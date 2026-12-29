"""Run from project root: python -m scripts.start_lumi --build"""
import argparse
import os
from pathlib import Path
import subprocess
import uvicorn

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--build",action="store_true")
    a=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    frontend=root/"frontend"
    os.chdir(root)
    if a.build:
        if not (frontend/"public/Lumi_Assets/tokens/tokens.css").is_file():
            p.error("Copy your supplied Lumi_Assets folder to frontend/public first.")
        subprocess.run(["npm.cmd" if os.name=="nt" else "npm","run","build"],cwd=frontend,check=True)
    if not (frontend/"dist/index.html").is_file():
        p.error("Build frontend first with --build.")
    if not (frontend/"dist/Lumi_Assets/tokens/tokens.css").is_file():
        p.error("Built assets missing. Copy Lumi_Assets and rebuild.")
    print("Open http://127.0.0.1:8000 — use your local access token.")
    uvicorn.run("app.main:app",host="127.0.0.1",port=8000)

if __name__=="__main__":main()
