import logging

from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    NotFoundError,
    ConflictError,
)


logger = logging.getLogger(__name__)


def register_error_handlers(app):

    @app.exception_handler(NotFoundError)
    @app.exception_handler(FileNotFoundError)
    async def not_found(request, exc):
        return JSONResponse(
            status_code=404,
            content={"error": str(exc)},
        )

    @app.exception_handler(ConflictError)
    async def conflict(request, exc):
        return JSONResponse(
            status_code=409,
            content={"error": str(exc)},
        )

    @app.exception_handler(PermissionError)
    async def forbidden(request, exc):
        return JSONResponse(
            status_code=403,
            content={"error": str(exc)},
        )

    @app.exception_handler(ValidationError)
    async def validation_error(request, exc):
        return JSONResponse(
            status_code=422,
            content={
                "error": "Invalid record data"
            },
        )

    @app.exception_handler(ValueError)
    async def bad_request(request, exc):
        return JSONResponse(
            status_code=400,
            content={"error": str(exc)},
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error(request, exc):
        return JSONResponse(
            status_code=409,
            content={
                "error": "Database constraint violation"
            },
        )

    @app.exception_handler(Exception)
    async def internal_error(request, exc):
        logger.error(
            "Unhandled error type: %s",
            type(exc).__name__,
        )

        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error"
            },
        )