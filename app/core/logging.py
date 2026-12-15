import logging
from logging.handlers import RotatingFileHandler

from app.core.config import config


def setup_logging():
    log_dir = config.settings.data_dir / "logs"

    log_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )

    file_handler = RotatingFileHandler(
        log_dir / "app.log",
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )

    console_handler = logging.StreamHandler()

    for handler in [file_handler, console_handler]:
        handler.setFormatter(formatter)

    logging.basicConfig(
        level=config.settings.log_level,
        handlers=[
            file_handler,
            console_handler,
        ],
        force=True,
    )


def get_logger(name: str):
    return logging.getLogger(name)