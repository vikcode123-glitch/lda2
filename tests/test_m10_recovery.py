"""Fault injection on disposable SQLite data only."""
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import assistant_cli


class RecoveryTests(unittest.TestCase):
    def test_process_crash_rolls_back_uncommitted_transaction(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crash.db"
            with sqlite3.connect(path) as conn:
                conn.execute("CREATE TABLE items (value TEXT)")
            code = (
                "import os,sqlite3,sys; "
                "c=sqlite3.connect(sys.argv[1]); "
                "c.execute('BEGIN IMMEDIATE'); "
                "c.execute(\"INSERT INTO items VALUES('not committed')\"); "
                "os._exit(3)"
            )
            result = subprocess.run([sys.executable, "-c", code, str(path)])
            self.assertEqual(result.returncode, 3)
            with sqlite3.connect(path) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)
                self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_backup_and_restore(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = root / "data"
            data.mkdir()
            with sqlite3.connect(data / "assistant.db") as conn:
                conn.execute("CREATE TABLE items (value TEXT)")
                conn.execute("INSERT INTO items VALUES('preserved')")
            with patch.object(assistant_cli, "config", SimpleNamespace(
                settings=SimpleNamespace(data_dir=data)
            )):
                assistant_cli.backup(root / "backup")
            restored = root / "restored"
            restored.mkdir()
            with patch.object(assistant_cli, "config", SimpleNamespace(
                settings=SimpleNamespace(data_dir=restored)
            )):
                assistant_cli.restore(root / "backup")
            with sqlite3.connect(restored / "assistant.db") as conn:
                self.assertEqual(conn.execute("SELECT value FROM items").fetchone()[0], "preserved")

    def test_damaged_database_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.db"
            path.write_bytes(b"not sqlite data")
            with self.assertRaises(sqlite3.DatabaseError):
                with sqlite3.connect(path) as conn:
                    conn.execute("PRAGMA integrity_check").fetchone()


if __name__ == "__main__":
    unittest.main()
