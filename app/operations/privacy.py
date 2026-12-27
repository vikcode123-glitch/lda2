"""Best-effort reversible text masking. Not a complete DLP solution."""
import re
from datetime import datetime

from app.operations.store import db, identifier

PATTERN = re.compile(
    r"(?i)(?P<iso>\b\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?\b)"
    r"|\b(?:sk-ant-[\w-]{10,}|AIza[\w-]{20,})\b"
    r"|\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"
    r"|(?<!\w)(?:\+?\d[\d .()-]{7,}\d)(?!\w)"
)
TOKEN = re.compile(r"\[PII_[a-f0-9]{32}\]")


def mask(thread_id, value):
    if isinstance(value, list):
        return [mask(thread_id, item) for item in value]
    if isinstance(value, dict):
        return {key: mask(thread_id, item) for key, item in value.items()}
    if not isinstance(value, str):
        return value

    def replace(match):
        original = match.group()
        # Keep ISO dates/times legible for scheduling (not a DOB-redaction policy).
        if match.group("iso"):
            try:
                datetime.fromisoformat(original)
                return original
            except ValueError:
                pass
        with db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT token FROM pii WHERE thread_id=? AND original=?",
                (thread_id, original),
            ).fetchone()
            if row:
                return row["token"]
            token = "[PII_" + identifier().replace("-", "") + "]"
            conn.execute("INSERT INTO pii VALUES(?,?,?)",
                         (thread_id, original, token))
            return token

    return PATTERN.sub(replace, value)


def unmask(thread_id, value):
    if isinstance(value, list):
        return [unmask(thread_id, item) for item in value]
    if isinstance(value, dict):
        return {key: unmask(thread_id, item) for key, item in value.items()}
    if not isinstance(value, str):
        return value

    def replace(match):
        with db() as conn:
            row = conn.execute(
                "SELECT original FROM pii WHERE thread_id=? AND token=?",
                (thread_id, match.group()),
            ).fetchone()
        return row["original"] if row else match.group()

    return TOKEN.sub(replace, value)
