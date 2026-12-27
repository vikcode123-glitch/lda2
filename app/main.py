from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.core.logging import setup_logging, get_logger

from app.api.records import router as records_router
from app.api.workspace import router as workspace_router
from app.api.search import router as search_router
from app.api.jobs import router as jobs_router
from app.api.chat import router as chat_router
from app.api.errors import register_error_handlers

from app.jobs.worker import job_worker
from app.api import knowledge

@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger = get_logger(__name__)

    await job_worker.start()
    logger.info("Application started")

    try:
        yield
    finally:
        await job_worker.stop()
        logger.info("Application stopped")


app = FastAPI(
    title="Local Desktop Assistant",
    description="Local-first AI assistant backend",
    version="0.4.0",
    lifespan=lifespan
)

register_error_handlers(app)

app.include_router(records_router)
app.include_router(workspace_router)
app.include_router(search_router)
app.include_router(jobs_router)
app.include_router(chat_router)
app.include_router(knowledge.router)


@app.get("/")
def root():
    return {
        "message": "Local Desktop Assistant"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}