"""Authenticated, allow-listed UI settings; never return provider credentials."""
import json
import logging
import os
import threading
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

from dotenv import dotenv_values
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import config

router = APIRouter(prefix="/api/ui", tags=["UI settings"])
LOCK = threading.RLock()
CONFIG_PATH = Path("config.json")


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] | None = None
    request_timeout: int | None = Field(default=None, ge=1, le=300)


def sources():
    env = {k.lower(): v for k, v in os.environ.items()}
    dotenv = {k.lower(): v for k, v in dotenv_values(".env", interpolate=False).items()}
    disk = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.exists() else {}
    return env, dotenv, disk


def provider_status(env, dot, disk):
    settings = config.settings
    def lookup(name):
        v = env.get(name) or dot.get(name) or getattr(settings, name, None) or disk.get(name)
        if hasattr(v, "get_secret_value"):
            v = v.get_secret_value()
        return str(v or "").strip()
    gemini = bool(lookup("gemini_api_key") or lookup("google_api_key"))
    claude = bool(lookup("anthropic_api_key"))
    gateway = bool(lookup("claude_gateway_api_key"))
    provider = lookup("llm_provider").lower()
    if provider in {"gemini", "google", "google_genai"}:
        state = "configured" if gemini else "missing"
    elif provider in {"claude", "anthropic"}:
        state = "configured" if claude else "missing"
    elif provider:
        state = "unknown"
    else:
        state = "unknown" if gemini or claude else "missing"
    return {"provider": provider if provider in {"gemini", "google", "google_genai", "claude", "anthropic"} else None,
            "key_status": state, "gemini_key_present": gemini, "claude_key_present": claude, "gateway_key_present": gateway}


def snapshot():
    env, dot, disk = sources()
    rows = []
    for name, label, restart in [
        ("app_name", "Application name", True),
        ("data_dir", "Data folder", True),
        ("log_level", "Log level", False),
        ("request_timeout", "Request timeout (seconds)", False),
    ]:
        value = getattr(config.settings, name, None)
        if value is None:
            continue
        source = ("environment" if name in env else "dotenv" if name in dot
                  else "config.json" if name in disk else "default")
        rows.append({"key": name, "label": label, "value": str(value) if isinstance(value, Path) else value,
                     "source": source, "requires_restart": restart,
                     "editable": not restart and source not in {"environment", "dotenv"},
                     "validation": "valid"})
    return {"settings": rows, "llm": provider_status(env, dot, disk),
            "precedence": ["environment", "dotenv", "config.json", "default"]}


@router.get("/settings")
def settings():
    with LOCK:
        try:
            return snapshot()
        except (OSError, ValueError):
            raise HTTPException(500, "Could not inspect local settings")


def atomic_write(contents):
    name = None
    try:
        with NamedTemporaryFile(mode="wb", dir=CONFIG_PATH.resolve().parent,
                                prefix=".ui-config-", delete=False) as f:
            name = f.name
            f.write(contents)
        os.replace(name, CONFIG_PATH)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


@router.patch("/settings")
def update_settings(data: SettingsPatch):
    changes = data.model_dump(exclude_none=True)
    with LOCK:
        env, dot, disk = sources()
        for key in changes:
            if key in env or key in dot:
                raise HTTPException(409, "Setting is overridden by environment or .env")
            if not hasattr(config.settings, key):
                raise HTTPException(400, "Setting is unavailable")
        if not changes:
            return snapshot()
        previous = CONFIG_PATH.read_bytes() if CONFIG_PATH.exists() else None
        try:
            atomic_write(json.dumps({**disk, **changes}, indent=2).encode("utf-8"))
            config.reload()
            if any(getattr(config.settings, k) != v for k, v in changes.items()):
                raise ValueError("Setting did not take effect")
        except Exception:
            try:
                if previous is None:
                    CONFIG_PATH.unlink(missing_ok=True)
                else:
                    atomic_write(previous)
                config.reload()
            except Exception:
                logging.getLogger(__name__).error("Settings rollback failed")
                raise HTTPException(500, "Settings rollback failed; inspect config.json")
            raise HTTPException(400, "Settings could not be applied; previous configuration restored")
        return snapshot()
