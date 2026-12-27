import asyncio
import logging

from uuid import uuid4

from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect
)

from app.agents.graph import stream_graph


logger = logging.getLogger(__name__)

router = APIRouter()

CHAT_LOCK = asyncio.Lock()

STREAM_END = object()


def next_event(iterator):

    return next(
        iterator,
        STREAM_END
    )


@router.websocket("/ws/chat/{thread_id}")
async def chat(
    websocket: WebSocket,
    thread_id: str
):

    await websocket.accept()

    try:

        while True:

            message = (
                await websocket.receive_text()
            ).strip()

            request_id = str(uuid4())

            if not message:

                await websocket.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "message": "Message cannot be empty."
                })

                continue

            if len(message) > 4000:

                await websocket.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "message": "Message is too long."
                })

                continue

            iterator = None

            try:

                async with CHAT_LOCK:

                    await websocket.send_json({
                        "type": "start",
                        "request_id": request_id,
                        "thread_id": thread_id
                    })

                    iterator = stream_graph(
                        message,
                        thread_id
                    )

                    try:

                        while True:

                            event = await asyncio.to_thread(
                                next_event,
                                iterator
                            )

                            if event is STREAM_END:

                                break

                            await websocket.send_json({
                                **event,
                                "request_id": request_id
                            })

                    finally:

                        if iterator is not None:

                            await asyncio.to_thread(
                                iterator.close
                            )

                    await websocket.send_json({
                        "type": "done",
                        "request_id": request_id
                    })

            except WebSocketDisconnect:

                raise

            except Exception:

                logger.exception(
                    "Assistant execution failed"
                )

                await websocket.send_json({
                    "type": "error",
                    "request_id": request_id,
                    "message": (
                        "Assistant execution failed. "
                        "Please check the backend logs."
                    )
                })

    except WebSocketDisconnect:

        logger.info(
            "Chat client disconnected"
        )