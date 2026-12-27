"""Run from the project root. Stop the server before backup/restore/erase."""
import argparse
import json
import shutil
import sqlite3
from pathlib import Path

from app.core.config import config
from app.operations import policy, store
from app.operations.access import local_token


def backup(destination):
    data = config.settings.data_dir.resolve()
    target = Path(destination).resolve()
    if target.exists() or target.is_relative_to(data) or data.is_relative_to(target):
        raise ValueError("Choose a new backup directory outside the data directory")
    target.mkdir(parents=True)
    for source in data.rglob("*"):
        if source.is_symlink() or not source.is_file() or source.name == "api_token":
            continue
        if source.name.endswith(("-wal", "-shm", "-journal")):
            continue
        output = target / source.relative_to(data)
        output.parent.mkdir(parents=True, exist_ok=True)
        if source.suffix == ".db":
            with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as original:
                with sqlite3.connect(output) as copy:
                    original.backup(copy)
                    check = copy.execute("PRAGMA integrity_check").fetchone()[0]
                    if check != "ok":
                        raise RuntimeError("Backup integrity check failed")
        else:
            shutil.copy2(source, output)
    # Marker: restore only from a directory created by this command.
    (target / "assistant-backup.json").write_text(json.dumps({
        "format": 1, "created": store.now(), "includes_workspace": False
    }), encoding="utf-8")
    return str(target)


def restore(source):
    target = config.settings.data_dir.resolve()
    source = Path(source).resolve()
    if not (source / "assistant-backup.json").is_file():
        raise ValueError("Not an assistant backup directory")
    if source == target or source.is_relative_to(target) or target.is_relative_to(source):
        raise ValueError("Backup must be outside data directory")
    if any(target.iterdir()):
        raise ValueError("Restore requires an empty data directory; move old data aside first")
    for path in source.rglob("*"):
        if path.is_symlink():
            raise ValueError("Backup contains a symbolic link")
        if not path.is_file() or path.name in {
            "assistant-backup.json", "api_token"
        }:
            continue
        if path.suffix == ".db":
            with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as conn:
                if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("Damaged database: " + path.name)
    shutil.copytree(source, target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("assistant-backup.json", "api_token"),
                    symlinks=True)
    return str(target)


def erase_local(confirmation):
    data = config.settings.data_dir.resolve()
    expected = (Path.cwd() / "data").resolve()
    if data != expected or (Path.cwd() / "data").is_symlink():
        raise ValueError("Automatic erase is restricted to the default ./data folder")
    if confirmation != "ERASE-ASSISTANT-DATA":
        raise ValueError("Explicit confirmation required")
    shutil.rmtree(data)
    return {"removed": str(data), "note": "External backups, workspace, logs outside data and provider copies are not erased."}


def main():
    parser = argparse.ArgumentParser(description="Local assistant operations")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve")
    commands.add_parser("token")
    commands.add_parser("audit")
    commands.add_parser("usage")
    commands.add_parser("approvals")
    decision = commands.add_parser("decide")
    decision.add_argument("id")
    decision.add_argument("action", choices=["approve", "reject"])
    export = commands.add_parser("backup")
    export.add_argument("destination")
    recover = commands.add_parser("restore")
    recover.add_argument("source")
    erase = commands.add_parser("erase-local")
    erase.add_argument("--confirm", required=True)
    args = parser.parse_args()
    if args.command == "serve":
        import uvicorn
        uvicorn.run("app.main:app", host="127.0.0.1", port=8000, workers=1)
        return
    if args.command == "token":
        print(local_token())
        return
    if args.command == "audit":
        result = store.verify_audit()
    elif args.command == "usage":
        result = store.report_usage()
    elif args.command == "approvals":
        result = policy.approvals(status="pending")
    elif args.command == "decide":
        result = policy.decide(args.id, args.action == "approve")
    elif args.command == "backup":
        result = backup(args.destination)
    elif args.command == "restore":
        result = restore(args.source)
    else:
        result = erase_local(args.confirm)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
