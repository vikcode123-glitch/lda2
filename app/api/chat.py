import asyncio

import logging

logger = logging.getLogger(__name__)

from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect
)

from app.agents.graph import ask_graph

router = APIRouter()

# Serialize graph requests for the local prototype.
graph_lock = asyncio.Lock()


@router.websocket("/ws/chat")
async def chat(websocket: WebSocket):

    thread_id = websocket.query_params.get(
        "thread_id",
        "default"
    )

    await websocket.accept()

    try:

        while True:

            message = await websocket.receive_text()

            if not message.strip() or len(message) > 4000:

                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid message"
                })

                continue

            await websocket.send_json({
                "type": "start"
            })

            try:

                async with graph_lock:

                    response = await asyncio.to_thread(
                        ask_graph,
                        message,
                        thread_id
                    )

                await websocket.send_json({
                    "type": "chunk",
                    "content": response
                })

                await websocket.send_json({
                    "type": "done"
                })

            except Exception as e:

                logger.exception("Assistant execution failed")

                await websocket.send_json({
                    "type": "error",
                    "message": str(e)
                })

    except WebSocketDisconnect:
        pass