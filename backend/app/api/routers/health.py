"""GET /health — basic liveness + mode summary."""
from __future__ import annotations

from fastapi import APIRouter

from ...library.retrieval import load_library
from ..deps import llm_mode
from ..schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
def health() -> HealthResponse:
    mode, model = llm_mode()
    return HealthResponse(
        status="ok", llm_mode=mode, llm_model=model,
        library_size=len(load_library()),
    )
