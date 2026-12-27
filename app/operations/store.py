"""Small local SQLite ledger, independent of assistant.db migrations."""
import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from uuid import uuid4

from app.core.config import config


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)


def identifier():
    return str(uuid4())


def now():
    return int(time.time())


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, thread_id TEXT NOT NULL,
    status TEXT NOT NULL, detail TEXT NOT NULL, created INTEGER NOT NULL,
    updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    seq INTEGER PRIMARY KEY AUTOINCREMENT, stamp INTEGER NOT NULL,
    event TEXT NOT NULL, run_id TEXT NOT NULL, detail TEXT NOT NULL,
    previous TEXT NOT NULL, digest TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY, run_id TEXT NOT NULL, agent TEXT NOT NULL,
    tool TEXT NOT NULL, args TEXT NOT NULL, status TEXT NOT NULL,
    deadline INTEGER NOT NULL, result TEXT
);
CREATE TABLE IF NOT EXISTS usage (
    id TEXT PRIMARY KEY, run_id TEXT NOT NULL, agent TEXT NOT NULL,
    stamp INTEGER NOT NULL, input_tokens INTEGER, output_tokens INTEGER,
    estimated_usd REAL, latency_ms INTEGER, status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pii (
    thread_id TEXT NOT NULL, original TEXT NOT NULL, token TEXT NOT NULL,
    PRIMARY KEY(thread_id, original), UNIQUE(thread_id, token)
);
CREATE TABLE IF NOT EXISTS feedback (
    query TEXT PRIMARY KEY, agent TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS custom_agents (
    name TEXT PRIMARY KEY, description TEXT NOT NULL, tools TEXT NOT NULL
);
"""


@contextmanager
def db():
    path = config.settings.data_dir / "operations.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=10000")
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def record(event, run_id="", detail=None):
    # Never put message bodies, tool arguments, API keys or raw PII here.
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT digest FROM audit ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        previous = row["digest"] if row else "GENESIS"
        stamp = now()
        data = encode(detail or {})
        digest = hashlib.sha256(
            encode([previous, stamp, event, run_id, data]).encode()
        ).hexdigest()
        conn.execute(
            """INSERT INTO audit(stamp,event,run_id,detail,previous,digest)
               VALUES(?,?,?,?,?,?)""",
            (stamp, event, run_id, data, previous, digest),
        )


def verify_audit():
    with db() as conn:
        rows = conn.execute("SELECT * FROM audit ORDER BY seq").fetchall()
    previous = "GENESIS"
    for row in rows:
        digest = hashlib.sha256(encode([
            previous, row["stamp"], row["event"], row["run_id"], row["detail"]
        ]).encode()).hexdigest()
        if row["previous"] != previous or row["digest"] != digest:
            return {"valid": False, "sequence": row["seq"]}
        previous = digest
    return {"valid": True, "entries": len(rows), "head": previous}


def new_run(kind, thread_id, detail=None):
    run_id = identifier()
    with db() as conn:
        conn.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?)",
                     (run_id, kind, thread_id, "running",
                      encode(detail or {}), now(), now()))
    record("run.started", run_id, {"kind": kind})
    return run_id


def get_run(run_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if not row:
        raise LookupError("Run not found")
    result = dict(row)
    result["detail"] = json.loads(result["detail"])
    return result


def set_run(run_id, status, detail=None):
    with db() as conn:
        if detail is None:
            conn.execute("UPDATE runs SET status=?,updated=? WHERE id=?",
                         (status, now(), run_id))
        else:
            conn.execute("UPDATE runs SET status=?,detail=?,updated=? WHERE id=?",
                         (status, encode(detail), now(), run_id))
    record("run." + status, run_id)


def list_runs(limit=50):
    with db() as conn:
        rows = conn.execute(
            """SELECT id,kind,thread_id,status,created,updated
               FROM runs ORDER BY created DESC LIMIT ?""", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def run_audit(run_id):
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM audit WHERE run_id=? ORDER BY seq", (run_id,)
        ).fetchall()
    return [dict(row) for row in rows]


def utc_day():
    return now() // 86400 * 86400


def report_usage():
    with db() as conn:
        data = conn.execute("""
            SELECT COUNT(*) AS calls,
                   SUM(COALESCE(input_tokens,0)) AS input_tokens,
                   SUM(COALESCE(output_tokens,0)) AS output_tokens,
                   SUM(estimated_usd) AS estimated_usd,
                   SUM(CASE WHEN estimated_usd IS NULL THEN 1 ELSE 0 END)
                       AS unknown_cost_calls,
                   AVG(latency_ms) AS average_latency_ms,
                   SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS failures
            FROM usage WHERE stamp>=?
        """, (utc_day(),)).fetchone()
    result = dict(data)
    result["period"] = "UTC day"
    result["forecast_30_days_usd"] = (
        round(result["estimated_usd"] * 30, 6)
        if result["estimated_usd"] is not None
        and not result["unknown_cost_calls"] else None
    )
    return result
