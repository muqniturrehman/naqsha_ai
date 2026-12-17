"""FastAPI application factory for the NaqshaAI backend."""
from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .db import init_engine
from .errors import install_handlers
from .routers import briefs, health, library, plans, projects, share

logger = logging.getLogger(__name__)


# Local-dev origins by default; set NAQSHA_CORS_ORIGINS to a
# comma-separated list on the deploy target to add production ones.
# A value of "*" allows any origin (for the public HF Space demo); we
# then also set allow_credentials=False because browsers reject "*" +
# credentials together.
from ..config import settings  # noqa: E402

_DEFAULT_ORIGINS = [
    "http://localhost:5173",   # Vite default
    "http://127.0.0.1:5173",
    "http://localhost:4173",   # Vite preview
    "http://127.0.0.1:4173",
]
_extra = [o.strip() for o in settings.extra_cors_origins.split(",") if o.strip()]
if "*" in _extra:
    ALLOWED_ORIGINS: list[str] = ["*"]
    _ALLOW_CREDENTIALS = False
else:
    ALLOWED_ORIGINS = list(dict.fromkeys(_DEFAULT_ORIGINS + _extra))
    _ALLOW_CREDENTIALS = True


@asynccontextmanager
async def _lifespan(_: FastAPI):
    init_engine()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="NaqshaAI Backend",
        version="0.5.0",
        description=(
            "LDA-rule-checked floor-plan generator for 5-marla plots in "
            "Lahore. Deterministic rule engine, LLM designer loop, "
            "team-drawn plan library. Pre-design aid — not an approved drawing."
        ),
        lifespan=_lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=_ALLOW_CREDENTIALS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    install_handlers(app)

    @app.middleware("http")
    async def _access_log(request: Request, call_next):
        t0 = time.monotonic()
        response = await call_next(request)
        dt = (time.monotonic() - t0) * 1000
        logger.info(
            "%s %s -> %d (%.1f ms)",
            request.method, request.url.path, response.status_code, dt,
        )
        return response

    app.include_router(health.router)
    app.include_router(briefs.router)
    app.include_router(plans.router)
    app.include_router(plans.jobs_router)
    app.include_router(library.router)
    app.include_router(projects.router)
    app.include_router(share.router)

    return app


app = create_app()
