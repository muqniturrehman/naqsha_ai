"""Plan endpoints: check, regenerate-walls, generate (SSE job), nl-edit (stub),
export/pdf (stub)."""
from __future__ import annotations

import json
import logging
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from ...ai.evaluator import score_plan
from ...ai.llm import LLM
from ...ai.nl_edit import (
    MAX_INSTRUCTION_CHARS,
    apply_nl_edit,
    explain_finding,
    suggest_fixes,
)
from ...ai.variants import Variant, generate_variants
from ...engine import check_plan
from ...estimate import AreaSchedule, CostEstimate, area_schedule, estimate_cost
from ...export.pdf import build_pdf
from ...geometry.openings import place_default_openings
from ...geometry.walls import regenerate_walls
from ...models.plan import Brief, Plan, Plot
from ...rules.loader import load_rules
from ..deps import get_llm
from ..errors import APIError
from ..jobs import iter_events, start_job, store
from ..rate_limit import ai_limiter_check, generate_limiter_check
from ..schemas import (
    CheckPlanRequest,
    CheckPlanResponse,
    ExplainFindingRequest,
    ExplainFindingResponse,
    ExportPdfRequest,
    FixSuggestionWire,
    GeneratePlanRequest,
    JobResult,
    JobStatus,
    NaturalEditRequest,
    NaturalEditResponse,
    PlanDiffSummary,
    RegenerateWallsRequest,
    RegenerateWallsResponse,
    RoomDiffItem,
    SuggestFixesRequest,
    SuggestFixesResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/plans", tags=["plans"])


@router.post("/check", response_model=CheckPlanResponse,
             summary="Run the rule engine against a plan (fast, synchronous)")
def check(req: CheckPlanRequest) -> CheckPlanResponse:
    report = check_plan(req.plan)
    return CheckPlanResponse(report=report,
                             score=score_plan(req.plan, report).as_dict())


@router.post("/regenerate-walls", response_model=RegenerateWallsResponse,
             summary="Regenerate walls (and optionally openings) from room polygons")
def regen(req: RegenerateWallsRequest) -> RegenerateWallsResponse:
    plan = req.plan.model_copy(deep=True)
    plan.walls = regenerate_walls(plan)
    if req.place_openings:
        plan.openings = place_default_openings(plan)
    return RegenerateWallsResponse(plan=plan)


# ---------- generate / SSE / job lookup ----------

jobs_router = APIRouter(prefix="/jobs", tags=["plans"])


@router.post("/generate", response_model=JobStatus, status_code=202,
             dependencies=[Depends(generate_limiter_check)],
             summary="Kick off a design job; returns a job_id to poll")
async def generate(
    req: GeneratePlanRequest, llm: LLM = Depends(get_llm),
) -> JobStatus:
    entry = store().create(brief=req.brief, plot=req.plot)
    await start_job(entry, llm, req.max_rounds, req.score_threshold)
    return JobStatus(
        job_id=entry.job_id, state=entry.state, created_at=entry.created_at,
    )


@jobs_router.get("/{job_id}", response_model=JobResult,
                 summary="Fetch the current status / final result of a job")
def job_result(job_id: str) -> JobResult:
    entry = store().get(job_id)
    if entry is None:
        raise APIError(code="job_not_found",
                       message=f"no job with id {job_id}", status_code=404)
    if entry.result is not None:
        return JobResult(job_id=job_id, **entry.result)
    return JobResult(
        job_id=job_id, state=entry.state, rounds=entry.rounds_run,
        error=entry.error,
    )


@jobs_router.get("/{job_id}/events",
                 summary="SSE stream of round-by-round log entries")
async def job_events(job_id: str) -> StreamingResponse:
    entry = store().get(job_id)
    if entry is None:
        raise APIError(code="job_not_found",
                       message=f"no job with id {job_id}", status_code=404)

    async def _stream():
        # Backfill: send any already-buffered events via iter_events, which
        # drains the queue in order.
        async for name, data in iter_events(entry):
            payload = json.dumps(data, default=str)
            yield f"event: {name}\ndata: {payload}\n\n"

    return StreamingResponse(_stream(), media_type="text/event-stream")


# ---------- Phase 8: NL edit, explain, suggest ----------

def _diff_to_wire(diff) -> PlanDiffSummary:
    return PlanDiffSummary(
        rooms=[RoomDiffItem(
            id=r.id, name=r.name, change=r.change,
            before=r.before, after=r.after,
        ) for r in diff.rooms],
        added_ids=list(diff.added_ids),
        removed_ids=list(diff.removed_ids),
        modified_ids=list(diff.modified_ids),
    )


def _token_dict(resp) -> dict[str, int]:
    return {
        "prompt": int(getattr(resp, "prompt_tokens", 0) or 0),
        "completion": int(getattr(resp, "completion_tokens", 0) or 0),
    }


@router.post("/nl-edit", response_model=NaturalEditResponse,
             dependencies=[Depends(ai_limiter_check)],
             summary="Apply a natural-language edit, returning a candidate plan or a clarifying question")
def nl_edit(
    req: NaturalEditRequest, llm: LLM = Depends(get_llm),
) -> NaturalEditResponse:
    if len(req.instruction) > MAX_INSTRUCTION_CHARS:
        raise APIError(
            code="instruction_too_long",
            message=(
                f"Instruction is {len(req.instruction)} characters; "
                f"the limit is {MAX_INSTRUCTION_CHARS}."
            ),
            status_code=400,
        )
    try:
        result = apply_nl_edit(req.plan, req.instruction, req.report, llm)
    except ValueError as e:
        raise APIError(code="bad_instruction", message=str(e),
                       status_code=400) from e
    except Exception as e:  # pragma: no cover - LLM transport errors
        logger.exception("nl-edit failed")
        raise APIError(code="llm_error", message=str(e),
                       status_code=502) from e

    tokens = _token_dict(result.llm)
    logger.info(
        "nl-edit instruction=%r status=%s tokens_in=%d tokens_out=%d",
        req.instruction[:120],
        "clarify" if result.clarifying_question else
        "error" if result.error else "edit",
        tokens["prompt"], tokens["completion"],
    )
    if result.error:
        return NaturalEditResponse(status="error", error=result.error, tokens=tokens)
    if result.clarifying_question:
        return NaturalEditResponse(
            status="clarify",
            clarifying_question=result.clarifying_question, tokens=tokens,
        )
    assert result.plan is not None and result.diff is not None and result.report is not None
    return NaturalEditResponse(
        status="edit", plan=result.plan,
        diff=_diff_to_wire(result.diff),
        report=result.report, tokens=tokens,
    )


@router.post("/explain-finding", response_model=ExplainFindingResponse,
             dependencies=[Depends(ai_limiter_check)],
             summary="Explain one compliance finding in plain language")
def explain(
    req: ExplainFindingRequest, llm: LLM = Depends(get_llm),
) -> ExplainFindingResponse:
    rules_by_id = {r.id: r for r in load_rules()}
    rule = rules_by_id.get(req.finding.rule_id)
    try:
        exp = explain_finding(req.finding, rule, llm, language=req.language)
    except Exception as e:  # pragma: no cover
        logger.exception("explain-finding failed")
        raise APIError(code="llm_error", message=str(e),
                       status_code=502) from e
    tokens = _token_dict(exp.llm)
    logger.info(
        "explain rule_id=%s lang=%s tokens_in=%d tokens_out=%d",
        req.finding.rule_id, req.language, tokens["prompt"], tokens["completion"],
    )
    return ExplainFindingResponse(text=exp.text, language=exp.language, tokens=tokens)


@router.post("/suggest-fixes", response_model=SuggestFixesResponse,
             dependencies=[Depends(ai_limiter_check)],
             summary="Propose up to 3 verified edits that fix a finding")
def suggest(
    req: SuggestFixesRequest, llm: LLM = Depends(get_llm),
) -> SuggestFixesResponse:
    try:
        result = suggest_fixes(req.plan, req.finding, llm)
    except Exception as e:  # pragma: no cover
        logger.exception("suggest-fixes failed")
        raise APIError(code="llm_error", message=str(e),
                       status_code=502) from e
    tokens = _token_dict(result.llm)
    logger.info(
        "suggest rule_id=%s raw=%d kept=%d tokens_in=%d tokens_out=%d",
        req.finding.rule_id, result.raw_proposals, len(result.suggestions),
        tokens["prompt"], tokens["completion"],
    )
    wire = [
        FixSuggestionWire(
            label=s.label, plan=s.plan,
            diff=_diff_to_wire(s.diff), report=s.report,
            fixes_target=s.fixes_target,
            introduces_new_legal_failure=s.introduces_new_legal_failure,
        )
        for s in result.suggestions
    ]
    return SuggestFixesResponse(
        suggestions=wire, raw_proposals=result.raw_proposals, tokens=tokens,
    )


@router.post(
    "/export/pdf",
    summary="Export the plan + compliance report as a multi-page PDF",
    responses={200: {"content": {"application/pdf": {}}}},
)
def export_pdf(req: ExportPdfRequest) -> Response:
    # Strip the optional data-URL prefix so the client can send either form.
    snap = req.snapshot_png_b64
    if snap and snap.startswith("data:"):
        _, _, snap = snap.partition(",")
        snap = snap or None

    report = req.report or check_plan(req.plan)
    try:
        pdf_bytes = build_pdf(
            plan=req.plan, report=report,
            project_name=req.project_name, snapshot_png_b64=snap,
            cost_tier=req.cost_tier, rate_per_sqft=req.rate_per_sqft,
        )
    except Exception as e:
        logger.exception("export_pdf failed")
        raise APIError(code="pdf_error", message=str(e),
                       status_code=500) from e

    safe_name = (req.project_name or "plan").replace('"', "").strip() or "plan"
    filename = f"{safe_name}.pdf".replace(" ", "_")
    # HTTP headers are latin-1: an Urdu name or an em dash used to crash this
    # endpoint with a 500.  Send an ASCII fallback plus the RFC 5987 UTF-8 name.
    ascii_name = filename.encode("ascii", "ignore").decode() or "plan.pdf"
    if ascii_name in (".pdf", "_.pdf"):
        ascii_name = "plan.pdf"
    disposition = (f'attachment; filename="{ascii_name}"; '
                   f"filename*=UTF-8''{quote(filename)}")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": disposition,
            "Cache-Control": "no-store",
        },
    )


@router.post("/export/dxf", status_code=501,
             summary="(Planned) Export the plan as a CAD DXF")
def export_dxf() -> None:
    # Not built for the MVP — see docs/decisions.md Phase 9 for the plan.
    raise APIError(
        code="not_implemented",
        message=(
            "/plans/export/dxf is planned but not built. See "
            "docs/decisions.md for the ezdxf approach we would use."
        ),
        status_code=501,
    )


# ---------- Pre-demo: estimate (area schedule + cost) and variants ----------


class EstimateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan: Plan
    tier: Literal["economy", "standard", "premium"] = "standard"
    rate_per_sqft: float | None = Field(default=None, gt=0, le=100_000)


class EstimateResponse(BaseModel):
    schedule: AreaSchedule
    cost: CostEstimate


@router.post("/estimate", response_model=EstimateResponse,
             summary="Room-by-room area schedule + indicative PKR cost/materials")
def estimate(req: EstimateRequest) -> EstimateResponse:
    return EstimateResponse(
        schedule=area_schedule(req.plan),
        cost=estimate_cost(req.plan, req.tier, req.rate_per_sqft),
    )


class VariantsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    brief: Brief
    plot: Plot
    base_plan: Plan | None = None


class VariantsResponse(BaseModel):
    variants: list[Variant]


@router.post("/variants", response_model=VariantsResponse,
             summary="Three design variants for one brief, scored side by side")
def variants(req: VariantsRequest) -> VariantsResponse:
    return VariantsResponse(variants=generate_variants(req.brief, req.plot, req.base_plan))
