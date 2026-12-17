"""API-layer Pydantic request / response models.

These wrap the core Plan / Brief / ComplianceReport types from app.models
so the OpenAPI docs stay tidy and we can evolve the wire format without
touching the domain model.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..models.compliance import ComplianceReport, Finding
from ..models.plan import Brief, Facing, Plan, Plot

# ---------- /briefs/parse ----------

class ParseBriefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=4000)


class ParseBriefResponse(BaseModel):
    brief: Brief
    missing_fields: list[str]
    raw_llm_text: str | None = None


# ---------- /plans/check ----------

class CheckPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: Plan


class CheckPlanResponse(BaseModel):
    report: ComplianceReport
    # Deterministic 0-100 score (same scorer as the design loop).
    score: dict[str, float] | None = None


# ---------- /plans/regenerate-walls ----------

class RegenerateWallsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: Plan
    place_openings: bool = True


class RegenerateWallsResponse(BaseModel):
    plan: Plan


# ---------- /plans/generate ----------

class GeneratePlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brief: Brief
    plot: Plot
    max_rounds: int = Field(default=10, ge=1, le=10)
    score_threshold: float = Field(default=80.0, ge=0, le=100)


class JobStatus(BaseModel):
    job_id: str
    state: str                    # "queued" | "running" | "done" | "error"
    created_at: datetime
    rounds_run: int = 0
    message: str | None = None


class JobResult(BaseModel):
    job_id: str
    state: str
    plan: Plan | None = None
    report: ComplianceReport | None = None
    score: dict[str, Any] | None = None
    rounds: int = 0
    duration_s: float = 0.0
    all_hard_passed: bool = False
    used_fallback: bool = False
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_cost_usd: float = 0.0
    log: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


# ---------- /plans/nl-edit ----------

class NaturalEditRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: Plan
    instruction: str = Field(min_length=1, max_length=1000)
    report: ComplianceReport | None = None


class RoomDiffItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str
    change: str                                    # added | removed | modified | unchanged
    before: dict[str, Any] | None = None
    after: dict[str, Any] | None = None


class PlanDiffSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rooms: list[RoomDiffItem] = Field(default_factory=list)
    added_ids: list[str] = Field(default_factory=list)
    removed_ids: list[str] = Field(default_factory=list)
    modified_ids: list[str] = Field(default_factory=list)


class NaturalEditResponse(BaseModel):
    """One of: an edited plan, a clarifying question, or an error."""
    status: str                                    # "edit" | "clarify" | "error"
    plan: Plan | None = None
    diff: PlanDiffSummary | None = None
    report: ComplianceReport | None = None
    clarifying_question: str | None = None
    error: str | None = None
    tokens: dict[str, int] = Field(default_factory=dict)


# ---------- /plans/explain-finding ----------

class ExplainFindingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    finding: Finding
    language: str = Field(default="en", pattern="^(en|ur|roman-ur)$")


class ExplainFindingResponse(BaseModel):
    text: str
    language: str
    tokens: dict[str, int] = Field(default_factory=dict)


# ---------- /plans/suggest-fixes ----------

class SuggestFixesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: Plan
    finding: Finding


class FixSuggestionWire(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str
    plan: Plan
    diff: PlanDiffSummary
    report: ComplianceReport
    fixes_target: bool
    introduces_new_legal_failure: bool


class SuggestFixesResponse(BaseModel):
    suggestions: list[FixSuggestionWire] = Field(default_factory=list)
    raw_proposals: int = 0
    tokens: dict[str, int] = Field(default_factory=dict)


# ---------- /plans/export/pdf ----------

class ExportPdfRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: Plan
    report: ComplianceReport | None = None
    project_name: str = Field(default="Untitled 5-marla", max_length=200)
    # Optional 3D snapshot captured by the frontend; data URL prefix
    # ("data:image/png;base64,") is stripped by the handler.
    snapshot_png_b64: str | None = Field(default=None, max_length=8_000_000)
    cost_tier: Literal["economy", "standard", "premium"] = "standard"
    rate_per_sqft: float | None = Field(default=None, gt=0, le=100_000)


# ---------- /library ----------

class LibraryItem(BaseModel):
    id: str
    name: str
    facing: str
    bedrooms: int
    bathrooms: int
    note: str | None = None


class LibraryItemFull(BaseModel):
    id: str
    name: str
    plan: Plan


# ---------- /projects ----------

class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    plan: Plan | None = None
    brief_text: str | None = None


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = None
    plan: Plan | None = None
    brief_text: str | None = None


class ProjectSummary(BaseModel):
    id: int
    name: str
    created_at: datetime
    updated_at: datetime
    latest_version: int
    brief_text: str | None = None


class ProjectDetail(ProjectSummary):
    plan: Plan | None = None


# ---------- /health ----------

class HealthResponse(BaseModel):
    status: str = "ok"
    llm_mode: str                 # "real" | "mock"
    llm_model: str
    library_size: int


# Re-export for OpenAPI Browse:
__all__ = [
    "ParseBriefRequest", "ParseBriefResponse",
    "CheckPlanRequest", "CheckPlanResponse",
    "RegenerateWallsRequest", "RegenerateWallsResponse",
    "GeneratePlanRequest", "JobStatus", "JobResult",
    "NaturalEditRequest", "NaturalEditResponse",
    "PlanDiffSummary", "RoomDiffItem",
    "ExplainFindingRequest", "ExplainFindingResponse",
    "SuggestFixesRequest", "SuggestFixesResponse", "FixSuggestionWire",
    "ExportPdfRequest",
    "LibraryItem", "LibraryItemFull",
    "ProjectCreate", "ProjectUpdate", "ProjectSummary", "ProjectDetail",
    "HealthResponse",
    "Brief", "Plan", "Plot", "Facing",
]
