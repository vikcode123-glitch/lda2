"""Conversation metadata and durable cancellation flags in operations.db.
Chat messages remain in LangGraph checkpoints; there is no duplicate transcript.
"""
import json
import re
from contextlib import contextmanager

from app.operations import store

NEW_TITLE = "New conversation"


@contextmanager
def db():
    with store.db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_threads (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0,
                created INTEGER NOT NULL, updated INTEGER NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_stop_requests (
                run_id TEXT PRIMARY KEY, requested INTEGER NOT NULL
            )
        """)
        yield conn


def validate_id(thread_id):
    if not isinstance(thread_id, str) or not re.fullmatch(r"[\w-]{1,100}", thread_id):
        raise ValueError("Invalid thread ID")
    if thread_id.lower().startswith("preview-"):
        raise ValueError("Preview threads are internal")
    return thread_id


def clean_title(title):
    title = title.strip()
    if not title or len(title) > 120:
        raise ValueError("Title must contain 1–120 characters")
    return title


def import_runs(conn):
    # Import past M10 chat threads without changing their checkpoints.
    conn.execute("""
        INSERT OR IGNORE INTO chat_threads(id,title,archived,created,updated)
        SELECT thread_id,thread_id,0,MIN(created),MAX(updated)
        FROM runs WHERE kind='chat' AND thread_id NOT LIKE 'preview-%'
        GROUP BY thread_id
    """)


def public(row):
    result = dict(row)
    result["archived"] = bool(result["archived"])
    return result


def get(thread_id):
    validate_id(thread_id)
    with db() as conn:
        import_runs(conn)
        row = conn.execute("SELECT * FROM chat_threads WHERE id=?", (thread_id,)).fetchone()
    if row is None:
        raise LookupError("Conversation not found")
    return public(row)


def create(title=NEW_TITLE):
    thread_id = store.identifier()
    stamp = store.now()
    with db() as conn:
        conn.execute("INSERT INTO chat_threads VALUES(?,?,0,?,?)",
                     (thread_id, clean_title(title), stamp, stamp))
    return get(thread_id)


def begin(thread_id, message):
    validate_id(thread_id)
    stamp = store.now()
    title = " ".join(message.split())[:75] or NEW_TITLE
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        import_runs(conn)
        conn.execute("INSERT OR IGNORE INTO chat_threads VALUES(?,?,0,?,?)",
                     (thread_id, title, stamp, stamp))
        row = conn.execute("SELECT * FROM chat_threads WHERE id=?", (thread_id,)).fetchone()
        if row["archived"]:
            raise ValueError("Conversation is archived; restore it first")
        conn.execute("""UPDATE chat_threads SET title=CASE WHEN title=? THEN ? ELSE title END,
                        updated=? WHERE id=?""", (NEW_TITLE, title, stamp, thread_id))


def touch(thread_id):
    if thread_id.lower().startswith("preview-"):
        return
    with db() as conn:
        conn.execute("UPDATE chat_threads SET updated=? WHERE id=?", (store.now(), thread_id))


def list_threads(archived=False, limit=100, offset=0):
    with db() as conn:
        import_runs(conn)
        rows = conn.execute("""
            SELECT t.*, (SELECT r.status FROM runs r
               WHERE r.kind='chat' AND r.thread_id=t.id ORDER BY r.created DESC,r.rowid DESC LIMIT 1)
               AS last_run_status
            FROM chat_threads t WHERE t.archived=?
            ORDER BY t.updated DESC,t.id LIMIT ? OFFSET ?
        """, (int(archived), limit, offset)).fetchall()
    return [public(row) for row in rows]


def rename(thread_id, title):
    get(thread_id)
    with db() as conn:
        conn.execute("UPDATE chat_threads SET title=?,updated=? WHERE id=?",
                     (clean_title(title), store.now(), thread_id))
    return get(thread_id)


def archive(thread_id, archived):
    get(thread_id)
    with db() as conn:
        conn.execute("UPDATE chat_threads SET archived=?,updated=? WHERE id=?",
                     (int(archived), store.now(), thread_id))
    return get(thread_id)


def latest_run(thread_id):
    with store.db() as conn:
        row = conn.execute("""
            SELECT id,status FROM runs WHERE kind='chat' AND thread_id=?
            ORDER BY created DESC,rowid DESC LIMIT 1
        """, (thread_id,)).fetchone()
    return dict(row) if row else None


def request_stop(run_id):
    # Do not revoke actions already executing/completed.
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("INSERT OR IGNORE INTO chat_stop_requests VALUES(?,?)",
                     (run_id, store.now()))
        conn.execute("""UPDATE approvals SET status='cancelled'
                        WHERE run_id=? AND status IN ('pending','approved')""", (run_id,))
    store.record("run.stop_requested", run_id)


def stop_requested(run_id):
    with db() as conn:
        return conn.execute("SELECT 1 FROM chat_stop_requests WHERE run_id=?",
                            (run_id,)).fetchone() is not None


def stopped_tool_result(run_id, approval_id):
    if approval_id:
        with store.db() as conn:
            row = conn.execute("SELECT status,result FROM approvals WHERE id=? AND run_id=?",
                               (approval_id, run_id)).fetchone()
        if row:
            if row["status"] in {"completed", "failed"} and row["result"]:
                return json.loads(row["result"])
            if row["status"] == "executing":
                return {"status": "uncertain", "reason": "Already claimed; inspect records"}
    return {"status": "cancelled"}
