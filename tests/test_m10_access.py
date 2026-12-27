import unittest
from unittest.mock import patch

from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient

from app.operations import access


class AccessTests(unittest.TestCase):
    def test_http_and_ws_auth(self):
        app = FastAPI()
        app.add_middleware(access.LocalAccessMiddleware)

        @app.get("/private")
        def private():
            return {"ok": True}

        @app.websocket("/ws")
        async def socket(ws: WebSocket):
            if await access.ws_authorize(ws):
                await ws.send_json({"ok": True})
                await ws.close()

        token = "secret-test-token-123456789012345"
        with patch.object(access, "local_token", return_value=token):
            with TestClient(app) as client:
                self.assertEqual(client.get("/private").status_code, 401)
                self.assertEqual(client.get("/private", headers={
                    "X-Assistant-Token": token}).status_code, 200)
                with client.websocket_connect("/ws", subprotocols=["assistant.v1", token],
                    headers={"Origin": "http://localhost:5173"}) as ws:
                    self.assertEqual(ws.receive_json(), {"ok": True})


if __name__ == "__main__":
    unittest.main()
