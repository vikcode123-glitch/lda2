"""Offline SQLite backup. Stop the backend and other local writers first."""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from app.operations import ui_data,ui_monitoring

def backup():
    with ui_data.server_guard():
        folder=ui_data.root()/"backups"
        if folder.is_symlink():raise RuntimeError("Unsafe backup directory")
        destination=folder/datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        destination.mkdir(parents=True,exist_ok=False)
        count=0
        try:
            for name in ui_data.DBS:
                source=ui_data.checked(name)
                if not source.exists():continue
                with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as reader:
                    with closing(sqlite3.connect(destination/name)) as writer:
                        reader.backup(writer)
                count+=1
            if not count:raise RuntimeError("No databases exist")
            (destination/"COMPLETE").write_text(str(count),encoding="utf-8")
            ui_monitoring.mark("backup")
        except Exception:
            print("Backup failed; do not restore the incomplete backup.")
            raise
        return destination

if __name__=="__main__":print("Private database backup:",backup())
