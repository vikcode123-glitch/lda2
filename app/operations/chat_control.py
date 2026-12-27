"""Per-thread cooperative cancellation, in one local server process."""
from contextlib import contextmanager
from dataclasses import dataclass, field
import threading

from app.operations import threads

GUARD = threading.Lock()
ACTIVE = {}
BY_RUN = {}


@dataclass
class Control:
    thread_id: str
    event: threading.Event = field(default_factory=threading.Event)
    run_id: str | None = None
    phase: str = "queued"


@contextmanager
def reserve(thread_id):
    with GUARD:
        if thread_id in ACTIVE:
            raise ValueError("Conversation already has an active request")
        control = Control(thread_id)
        ACTIVE[thread_id] = control
    try:
        yield control
    finally:
        with GUARD:
            ACTIVE.pop(thread_id, None)
            if control.run_id:
                BY_RUN.pop(control.run_id, None)


def bind(control, run_id):
    with GUARD:
        control.run_id = run_id
        control.phase = "running"
        BY_RUN[run_id] = control
        if threads.stop_requested(run_id):
            control.event.set()
        if control.event.is_set():
            threads.request_stop(run_id)


def active_info(thread_id):
    with GUARD:
        control = ACTIVE.get(thread_id)
        if control is None:
            return None
        return {"run_id": control.run_id,
                "status": "cancel_requested" if control.event.is_set() else control.phase}


def cancelled(run_id):
    with GUARD:
        control = BY_RUN.get(run_id)
        if control is not None:
            return control.event.is_set()
    return threads.stop_requested(run_id)


def request(thread_id, expected_run_id=None):
    with GUARD:
        control = ACTIVE.get(thread_id)
        if control is None:
            return None
        if expected_run_id is not None and expected_run_id != control.run_id:
            raise ValueError("Run changed; refresh conversation status")
        control.event.set()
        if control.run_id:
            threads.request_stop(control.run_id)
        return {"run_id": control.run_id, "status": "cancel_requested"}


@contextmanager
def graph_lock(lock, control):
    # A queued request can be stopped without waiting for another thread's model call.
    acquired = False
    try:
        while not control.event.is_set():
            if lock.acquire(timeout=0.1):
                acquired = True
                break
        yield acquired
    finally:
        if acquired:
            lock.release()
