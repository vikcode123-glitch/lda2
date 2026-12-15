import json

import pytest
from pydantic import ValidationError

from app.core.config import Settings, ConfigManager


def test_valid_settings():
    settings = Settings(
        request_timeout=30
    )

    assert settings.request_timeout == 30


def test_invalid_timeout():
    with pytest.raises(ValidationError):
        Settings(request_timeout=-1)


def test_invalid_log_level():
    with pytest.raises(ValidationError):
        Settings(log_level="INVALID")


def test_config_precedence(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    (tmp_path / "config.json").write_text(
        json.dumps({"request_timeout": 10})
    )

    (tmp_path / ".env").write_text(
        "REQUEST_TIMEOUT=20"
    )

    monkeypatch.setenv("REQUEST_TIMEOUT", "40")

    assert Settings().request_timeout == 40

    monkeypatch.delenv("REQUEST_TIMEOUT")

    assert Settings().request_timeout == 20

    (tmp_path / ".env").unlink()

    assert Settings().request_timeout == 10

    (tmp_path / "config.json").unlink()

    assert Settings().request_timeout == 30


def test_runtime_reload(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("REQUEST_TIMEOUT", "30")

    manager = ConfigManager()

    monkeypatch.setenv("REQUEST_TIMEOUT", "60")

    manager.reload()

    assert manager.settings.request_timeout == 60


def test_unsafe_reload(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))

    manager = ConfigManager()

    monkeypatch.setenv(
        "DATA_DIR",
        str(tmp_path / "new"),
    )

    with pytest.raises(ValueError):
        manager.reload()