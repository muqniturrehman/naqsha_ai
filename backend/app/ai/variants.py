"""Generate up to three design variants for one brief and compare them.

Variant A is the plan from the design loop (or demo cache) when the client
passes it in.  The others are the nearest *distinct* library layouts,
adapted to the plot; if the library runs out, a left-right mirror of the
base plan is used (porch on the other side).  Every variant goes through
the same deterministic pipeline: walls -> default openings -> rule engine
-> deterministic score -> area schedule -> indicative cost.  No LLM call,
so this works in demo mode and offline.
"""
from __future__ import annotations

import logging
from uuid import uuid4

from pydantic import BaseModel

from ..engine import check_plan
from ..estimate import area_schedule, estimate_cost
from ..geometry.openings import place_default_openings
from ..geometry.walls import regenerate_walls
from ..library.adapt import adapt_to_plot
from ..library.retrieval import find_similar, load_library
from ..models.compliance import ComplianceReport
from ..models.plan import Brief, Plan, Plot
from .evaluator import score_plan

logger = logging.getLogger(__name__)
LETTERS = "ABC"


class Variant(BaseModel):
    key: str
    label: str
    source: str
    plan: Plan
    report: ComplianceReport
    score: dict[str, float]
    covered_area_sqft: float
    coverage_pct: float
    room_count: int
    cost_standard_pkr: float
    legal_fails: int
    advice_fails: int


def _signature(plan: Plan) -> tuple:
    rooms = []
    for f in plan.floors:
        for r in f.rooms:
            pts = tuple((round(p.x, 1), round(p.y, 1)) for p in r.polygon.outer)
            rooms.append(pts)  # geometry only: a relabelled room is not a new layout
    return tuple(sorted(rooms))


def _mirror(plan: Plan) -> Plan:
    p = plan.model_copy(deep=True)
    W = p.plot.width_ft
    for f in p.floors:
        for r in f.rooms:
            r.polygon.outer = [type(pt)(x=round(W - pt.x, 4), y=pt.y)
                               for pt in reversed(r.polygon.outer)]
            r.polygon.holes = [[type(pt)(x=round(W - pt.x, 4), y=pt.y) for pt in reversed(h)]
                               for h in r.polygon.holes]
    p.walls, p.openings, p.furniture = [], [], []
    return p


def _finish(plan: Plan, brief: Brief, plot: Plot, created_by: str) -> Plan:
    p = plan.model_copy(deep=True)
    p.meta = p.meta.model_copy(update={
        "plan_id": uuid4(), "brief": brief, "created_by": created_by,
    })
    p.plot = p.plot.model_copy(update={"facing": plot.facing})
    p.walls = regenerate_walls(p)
    p.openings = place_default_openings(p)
    return p


def _evaluate(key: str, label: str, source: str, plan: Plan, brief: Brief) -> Variant:
    report = check_plan(plan)
    score = score_plan(plan, report, brief)
    sched = area_schedule(plan)
    cost = estimate_cost(plan, "standard")
    return Variant(
        key=key, label=label, source=source, plan=plan, report=report,
        score=score.as_dict(),
        covered_area_sqft=sched.covered_area_sqft, coverage_pct=sched.coverage_pct,
        room_count=len(sched.rows), cost_standard_pkr=cost.total,
        legal_fails=sum(1 for f in report.legal if f.status == "fail"),
        advice_fails=sum(1 for f in report.recommendations if f.status == "fail"),
    )


def generate_variants(brief: Brief, plot: Plot, base_plan: Plan | None = None,
                      n: int = 3) -> list[Variant]:
    picked: list[tuple[str, str, Plan]] = []   # (label, source, plan)
    seen: set[tuple] = set()

    if base_plan is not None:
        bp = base_plan.model_copy(deep=True)
        if not bp.walls:
            bp.walls = regenerate_walls(bp)
        if not bp.openings:
            bp.openings = place_default_openings(bp)
        picked.append(("AI design", "Design loop result", bp))
        seen.add(_signature(bp))

    library = load_library()
    for m in find_similar(brief, plot, k=len(library), library=library):
        if len(picked) >= n:
            break
        try:
            adapted = adapt_to_plot(m.plan, plot.width_ft, plot.depth_ft)
        except Exception as e:  # plot too different for this template
            logger.info("variant: skip %s (%s)", m.path.name, e)
            continue
        sig = _signature(adapted)
        if sig in seen:
            continue
        seen.add(sig)
        name = m.path.stem.split("_", 3)[-1].replace("_", " ")
        picked.append(("Library layout", f"Reference: {name}",
                       _finish(adapted, brief, plot, "library")))

    # Not enough distinct layouts: offer mirrored versions.
    for label, _, plan in list(picked):
        if len(picked) >= n:
            break
        mir = _mirror(plan)
        sig = _signature(mir)
        if sig in seen:
            continue
        seen.add(sig)
        picked.append(("Mirrored", f"Mirror of {label.lower()}",
                       _finish(mir, brief, plot, plan.meta.created_by)))

    return [
        _evaluate(LETTERS[i], f"Variant {LETTERS[i]} · {label}", source, plan, brief)
        for i, (label, source, plan) in enumerate(picked[:n])
    ]
