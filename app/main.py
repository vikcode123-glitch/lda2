from app.core.config import config
from app.core.logging import (
    setup_logging,
    get_logger,
)
from app.core.observability import observer

from fastapi import FastAPI

from app.api.records import router as records_router
from app.api.workspace import router as workspace_router
from app.api.search import router as search_router
from app.api.errors import register_error_handlers


app = FastAPI(
    title="Local Desktop Assistant",
    description="Local-first AI assistant backend",
    version="0.3.0",
)

register_error_handlers(app)

app.include_router(records_router)
app.include_router(workspace_router)
app.include_router(search_router)


@app.get("/")
def root():
    return {
        "message": "Local Desktop Assistant",
        "milestone": 3,
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


def main():
    setup_logging()

    logger = get_logger(__name__)

    with observer.track("application_start") as run_id:
        logger.info("Application started")

        print(
            "Application:",
            config.settings.app_name,
        )

        print(
            "Data directory:",
            config.settings.data_dir,
        )

        print("Run ID:", run_id)


if __name__ == "__main__":
    main()