"""Local API access for the future desktop UI."""
import hmac
import os
import secrets

from fastapi import WebSocket
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import config
from app.operations.ui_shipping import public_ui

ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000", "http://127.0.0.1:8000"]


def local_token():
    supplied = os.getenv("ASSISTANT_API_TOKEN")
    if supplied:
        if len(supplied) < 32:
            raise RuntimeError("ASSISTANT_API_TOKEN must contain at least 32 characters")
        return supplied
    path = config.settings.data_dir / "api_token"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, "w") as file:
            file.write(secrets.token_urlsafe(32))
    token = path.read_text(encoding="utf-8").strip()
    if not token:
        raise RuntimeError("Local token file is empty")
    return token


def good_token(value):
    return bool(value) and hmac.compare_digest(value.encode(), local_token().encode())


class LocalAccessMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.method == "OPTIONS" or request.url.path in {
            "/", "/health", "/docs", "/openapi.json", "/redoc"
        }:
            return await call_next(request)
        if request.method in ("GET", "HEAD") and public_ui(request.url.path):
            return await call_next(request)
        if not good_token(request.headers.get("x-assistant-token")):
            return JSONResponse({"detail": "Local token required"}, status_code=401)
        return await call_next(request)


async def ws_authorize(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    protocols = websocket.scope.get("subprotocols", [])
    if (origin and origin not in ORIGINS) or "assistant.v1" not in protocols:
        await websocket.close(code=1008)
        return False
    if not any(good_token(p) for p in protocols if p != "assistant.v1"):
        await websocket.close(code=1008)
        return False
    await websocket.accept(subprotocol="assistant.v1")
    return True
