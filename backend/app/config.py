"""Backend-wide configuration. All values can be overridden by env vars.

See /docs/decisions.md for the rationale behind each default.
"""
from __future__ import annotations

import os

from pydantic import BaseModel


def _env_float(name: str, default: float) -> float:
    v = os.environ.get(name)
    if v is None or v == "":
        return default
    try:
        return float(v)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None or v == "":
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


class Settings(BaseModel):
    # Lahore conventionally uses 225 sq ft per marla; some societies use 272.25.
    marla_sq_ft: float = _env_float("NAQSHA_MARLA_SQ_FT", 225.0)

    # Default wall thicknesses. 9" exterior, 4.5" interior are typical for 5-marla
    # residential construction in Lahore. Both are overridable per wall in the editor.
    exterior_wall_thickness_ft: float = _env_float("NAQSHA_EXTERIOR_WALL_FT", 0.75)
    interior_wall_thickness_ft: float = _env_float("NAQSHA_INTERIOR_WALL_FT", 0.375)

    # Geometry tolerances (all in feet).
    #   snap_tolerance_ft  — half an inch; shared-edge detection, wall regeneration snap.
    #   overlap_tolerance_ft — overlap/outside-plot area threshold; anything below is noise.
    snap_tolerance_ft: float = _env_float("NAQSHA_SNAP_TOL_FT", 0.0417)
    overlap_tolerance_ft: float = _env_float("NAQSHA_OVERLAP_TOL_FT", 0.01)

    # Phase 10 demo safety: when true, /plans/generate for one of the
    # five demo briefs is served from a cached plan under
    # backend/demo_cache/*.json instead of calling the LLM. Any other
    # brief uses the live code path. UI never sees a "mode switch".
    demo_mode: bool = _env_bool("NAQSHA_DEMO_MODE", False)

    # Comma-separated list of extra CORS origins to allow (in addition
    # to the local-dev defaults). Set this on the deployment target so
    # the Vite dev server's allowlist does not ship into production.
    extra_cors_origins: str = os.environ.get("NAQSHA_CORS_ORIGINS", "")


settings = Settings()
