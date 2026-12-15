import json
import logging
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


class Settings(BaseSettings):
    app_name: str = "Local Desktop Assistant"

    log_level: Literal[
        "DEBUG", "INFO", "WARNING", "ERROR"
    ] = "INFO"

    data_dir: Path = Path("./data")

    request_timeout: int = Field(
        default=30,
        gt=0,
        le=300,
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls,
        init_settings,
        env_settings,
        dotenv_settings,
        file_secret_settings,
    ):
        def json_settings():
            path = Path("config.json")

            if not path.exists():
                return {}

            return json.loads(
                path.read_text(encoding="utf-8")
            )

        return (
            init_settings,
            env_settings,
            dotenv_settings,
            json_settings,
        )


class ConfigManager:
    def __init__(self):
        self._settings = Settings()

        self._settings.data_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    @property
    def settings(self):
        return self._settings

    def reload(self):
        new_settings = Settings()

        restart_required = (
            "data_dir",
            "app_name",
        )

        for field in restart_required:
            if getattr(new_settings, field) != getattr(
                self._settings, field
            ):
                raise ValueError(
                    f"{field} requires a restart"
                )

        self._settings = new_settings

        logging.getLogger().setLevel(
            new_settings.log_level
        )

        return self._settings


config = ConfigManager()