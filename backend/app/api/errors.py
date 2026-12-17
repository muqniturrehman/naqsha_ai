"""Consistent error envelope + FastAPI exception handlers.

All errors leave the API as:
    {"error_code": "snake_case_code",
     "message":    "human-readable string",
     "details":    {...}}

Internal callers raise `APIError` with the code + status.  FastAPI's
built-in HTTPException and Pydantic ValidationError are also translated
by the handlers below so the client never sees the default FastAPI
shape.
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class APIError(Exception):
    """Base application error carrying our error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def _envelope(code: str, message: str, details: dict[str, Any] | None = None) -> dict:
    return {
        "error_code": code,
        "message": message,
        "details": details or {},
    }


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIError)
    async def _api_error(_: Request, exc: APIError):
        logger.info("APIError %s: %s", exc.code, exc.message)
        return JSONResponse(
            status_code=exc.status_code,
            content=_envelope(exc.code, exc.message, exc.details),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_exc(_: Request, exc: StarletteHTTPException):
        code = {
            401: "unauthorized",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            429: "rate_limited",
        }.get(exc.status_code, "http_error")
        return JSONResponse(
            status_code=exc.status_code,
            content=_envelope(code, str(exc.detail)),
        )

    @app.exception_handler(RequestValidationError)
    async def _req_validation(_: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content=_envelope(
                "validation_error",
                "request payload failed validation",
                {"errors": exc.errors()},
            ),
        )

    @app.exception_handler(ValidationError)
    async def _pyd_validation(_: Request, exc: ValidationError):
        return JSONResponse(
            status_code=422,
            content=_envelope(
                "validation_error",
                "object failed Pydantic validation",
                {"errors": exc.errors()},
            ),
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        logger.exception("unhandled server error: %s", exc)
        return JSONResponse(
            status_code=500,
            content=_envelope("internal_error",
                              "internal server error — see server logs"),
        )
