import asyncio
import json
import re
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.agents.graph import stream_graph, resume_graph
from app.operations.access import ws_authorize

router = APIRouter(tags=["streaming"])


async def send_stream(websocket, generator, request_id):
    # All graph operations for this generator run in one worker thread.
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue()

    def produce():
        try:
            for event in generator:
                loop.call_soon_threadsafe(queue.put_nowait, event)
        except Exception as exc:
            public = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            loop.call_soon_threadsafe(queue.put_nowait,
                                      {"type": "error", "message": public})
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, None)

    task = asyncio.create_task(asyncio.to_thread(produce))
    status = "completed"
    while True:
        event = await queue.get()
        if event is None:
            break
        if event["type"] == "approval_required":
            status = "waiting_approval"
        if event["type"] == "error":
            status = "failed"
        await websocket.send_json({**event, "request_id": request_id})
    await task
    await websocket.send_json({"type": "done", "request_id": request_id, "status": status})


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
    except WebSocketDisconnect:
        pass
