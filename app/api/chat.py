import asyncio
import json
import re
import threading
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.agents.graph import stream_graph, resume_graph
from app.operations.access import ws_authorize

router = APIRouter(tags=["streaming"])


# Keep detached producers alive until their graph finishes (single worker).
BACKGROUND = set()


async def send_stream(websocket, generator, request_id):
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue()
    detached = threading.Event()

    def emit(event):
        if not detached.is_set():
            try:
                loop.call_soon_threadsafe(queue.put_nowait, event)
            except RuntimeError:
                detached.set()

    def produce():
        try:
            for event in generator:
                emit(event)
        except Exception as exc:
            public = str(exc) if isinstance(exc, (ValueError, LookupError)) else type(exc).__name__
            emit({"type": "error", "message": public})
        finally:
            emit(None)

    task = asyncio.create_task(asyncio.to_thread(produce))
    BACKGROUND.add(task)
    task.add_done_callback(BACKGROUND.discard)
    status = "completed"
    try:
        while True:
            event = await queue.get()
            if event is None:
                break
            if event["type"] == "approval_required":
                status = "waiting_approval"
            elif event["type"] == "run_status":
                status = event["status"]
            elif event["type"] == "error":
                status = "failed"
            await websocket.send_json({**event, "request_id": request_id})
        await task
        await websocket.send_json({"type": "done", "request_id": request_id, "status": status})
    finally:
        # Disconnect does not roll back the graph. The frontend can re-read
        # checkpoint history/status without re-sending the user message.
        detached.set()


@router.websocket("/ws/chat/{thread_id}")
async def chat_socket(websocket: WebSocket, thread_id: str):
    if not re.fullmatch(r"[\w-]{1,100}", thread_id):
        await websocket.close(code=1008)
        return
    if not await ws_authorize(websocket):
        return
    try:
        while True:
            raw = await websocket.receive_text()
            request_id = str(uuid4())
            if not raw.strip() or len(raw) > 5000:
                await websocket.send_json({"type": "error", "message": "Invalid message",
                                           "request_id": request_id})
                await websocket.send_json({"type": "done", "request_id": request_id, "status": "failed"})
                continue
            try:
                data = json.loads(raw)
                if not isinstance(data, dict):
                    data = {"message": raw}
            except ValueError:
                data = {"message": raw}
            if data.get("type") == "resume":
                generator = resume_graph(thread_id)
            else:
                message = data.get("message")
                if not isinstance(message, str) or not message.strip() or len(message) > 4000:
                    await websocket.send_json({"type": "error", "message": "Invalid message",
                                               "request_id": request_id})
                    await websocket.send_json({"type": "done", "request_id": request_id, "status": "failed"})
                    continue
                if type(data.get("dry_run", False)) is not bool:
                    await websocket.send_json({"type": "error", "message": "Invalid dry_run",
                                               "request_id": request_id})
                    await websocket.send_json({"type": "done", "request_id": request_id, "status": "failed"})
                    continue
                agent = data.get("agent")
                if agent is not None and (not isinstance(agent, str) or len(agent) > 100):
                    await websocket.send_json({"type": "error", "message": "Invalid assistant",
                                               "request_id": request_id})
                    await websocket.send_json({"type": "done", "request_id": request_id, "status": "failed"})
                    continue
                generator = stream_graph(message, thread_id, data.get("dry_run", False), agent)
            await websocket.send_json({"type": "start", "request_id": request_id,
                                       "thread_id": thread_id})
            await send_stream(websocket, generator, request_id)
    except (WebSocketDisconnect, OSError):
        pass
