import os

# Keep traces on this computer. Do this before importing agent modules.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import config
from app.core.logging import setup_logging, get_logger
from app.core.observability import observer
from app.api.records import router as records_router
from app.api.workspace import router as workspace_router
from app.api.search import router as search_router
from app.api.jobs import router as jobs_router
from app.api.chat import router as chat_router
from app.api.operations import router as operations_router
from app.api.reminders import router as reminders_router
from app.api.threads import router as threads_router
from app.api.ui_settings import router as ui_settings_router
from app.api.ui_records import router as ui_records_router
from app.api.ui_calendar import router as ui_calendar_router
from app.api.ui_files import router as ui_files_router
from app.api.ui_operations import router as ui_operations_router
from app.api.ui_models import router as ui_models_router
from app.agents.graph import get_graph
from app.reminders.scheduler import reminder_scheduler
from app.api.ui_knowledge import router as ui_knowledge_router, legacy_router as legacy_knowledge_router
from app.knowledge.secure_index import recover as recover_knowledge_index
from app.api.ui_assistants import router as ui_assistants_router
from app.api.ui_trust import router as ui_trust_router
from app.api.ui_workflows import router as ui_workflows_router
from app.operations.ui_triggers import scheduler as workflow_scheduler
from app.operations.ui_data import server_guard
from app.api.errors import register_error_handlers
from app.jobs.worker import job_worker
from app.operations.access import LocalAccessMiddleware, ORIGINS, local_token
from app.operations import store, ui_monitoring, ui_shipping
from app.api.ui_monitoring import router as ui_monitoring_router


@asynccontextmanager
async def lifespan(app):
    with server_guard():
        setup_logging()
        local_token()
        with store.db():
            pass
        get_graph()  # Initialize the shared SQLite checkpointer before serving requests.
        recover_knowledge_index()
        await job_worker.start()
        try:
            await reminder_scheduler.start()
            try:
                await workflow_scheduler.start()
                try:
                    ui_monitoring.mark("startup")
                    yield
                finally:
                    await workflow_scheduler.stop()
            finally:
                await reminder_scheduler.stop()
        finally:
            await job_worker.stop()


app = FastAPI(
    title="Local Desktop Assistant",
    description="Local-first AI assistant backend (essential M1–M10)",
    version="0.10.2",
    lifespan=lifespan,
)
register_error_handlers(app)
app.add_middleware(ui_monitoring.DiagnosticMiddleware)
app.add_middleware(LocalAccessMiddleware)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])
for router in (
    records_router, workspace_router, search_router, jobs_router,
    chat_router, legacy_knowledge_router, ui_knowledge_router, ui_assistants_router, ui_trust_router, ui_workflows_router, operations_router, reminders_router, threads_router, ui_settings_router, ui_records_router, ui_calendar_router, ui_files_router, ui_operations_router, ui_models_router, ui_monitoring_router,
):
    app.include_router(router)


@app.get("/")
def root():
    response = ui_shipping.index_or_none()
    if response is not None:
        return response
    return {"message": "Local Desktop Assistant", "milestone": 10, "profile": "essential"}


@app.get("/health")
def health():
    return {"status": "healthy"}


ui_shipping.install(app)

def main():
    setup_logging()
    logger = get_logger(__name__)
    with observer.track("application_start") as run_id:
        logger.info("Application started")
        print(config.settings.app_name, config.settings.data_dir, run_id)


if __name__ == "__main__":
    main()
