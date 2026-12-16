from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.chat import router


app = FastAPI()
app.include_router(router)


def test_chat_streaming():
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as ws:
        ws.send_text("Hello")

        assert ws.receive_json()["type"] == "start"

        chunks = []

        while True:
            data = ws.receive_json()

            if data["type"] == "done":
                break

            chunks.append(data["content"])

        response = "".join(chunks)

        assert "Hello" in response
        assert len(chunks) > 1


def test_empty_message():
    client = TestClient(app)

    with client.websocket_connect("/ws/chat") as ws:
        ws.send_text("")

        assert ws.receive_json()["type"] == "error"