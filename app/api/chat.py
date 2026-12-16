import asyncio

from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect,
)


router = APIRouter(tags=["streaming"])


async def stream_response(message):
    response = (
        f"You said: {message}. "
        "This is a streamed response."
    )

    for word in response.split():
        await asyncio.sleep(0.15)
        yield word + " "


@router.websocket("/ws/chat")
async def chat_socket(websocket: WebSocket):
    await websocket.accept()

    try:
        while True:
            message = await websocket.receive_text()

            if not message.strip() or len(message) > 4000:
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid message",
                })

                continue

            await websocket.send_json({
                "type": "start",
            })

            async for chunk in stream_response(message):
                await websocket.send_json({
                    "type": "chunk",
                    "content": chunk,
                })

            await websocket.send_json({
                "type": "done",
            })

    except WebSocketDisconnect:
        pass