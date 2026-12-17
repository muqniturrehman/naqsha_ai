"""Deterministic score 0-100 for a plan + compliance report.

The score is a weighted sum of:
  * Hard (verified bylaw) rule pass rate                       40
  * Advice rule pass rate                                      20
  * Space efficiency (1 - circulation/plot)                    10
  * Brief satisfaction (requested rooms present ratio)         20
  * Natural light & ventilation (habitable rooms exterior/all) 10

The scorer is independent of the LLM — the evaluator node is deterministic
by design.  The LLM only writes plan JSON and natural-language summaries.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..engine import check_plan
from ..geometry.shapes import room_polygon
from ..models.compliance import ComplianceReport
from ..models.plan import Brief, Plan, RoomType

CIRCULATION_TYPES = {RoomType.lobby, RoomType.stair}
HABITABLE_TYPES = {
    RoomType.bedroom, RoomType.master_bedroom,
    RoomType.drawing_room, RoomType.dining, RoomType.tv_lounge,
    RoomType.kitchen, RoomType.prayer_room,
}
OPEN_AIR_TYPES = {RoomType.open_courtyard, RoomType.lawn, RoomType.car_porch}


@dataclass
class ScoreBreakdown:
    hard_rules: float = 0.0
    advice: float = 0.0
    efficiency: float = 0.0
    brief: float = 0.0
    light_vent: float = 0.0
    details: dict[str, float] = field(default_factory=dict)

    @property
    def total(self) -> float:
        return round(
            self.hard_rules + self.advice + self.efficiency
            + self.brief + self.light_vent,
            2,
        )

    def as_dict(self) -> dict[str, float]:
        return {
            "hard_rules": self.hard_rules,
            "advice": self.advice,
            "efficiency": self.efficiency,
            "brief": self.brief,
            "light_vent": self.light_vent,
            "total": self.total,
            **self.details,
        }


def _hard_rules_part(report: ComplianceReport) -> tuple[float, dict]:
    legal = [f for f in report.legal if not f.provisional]
    if not legal:
        return 40.0, {"legal_total": 0, "legal_passed": 0}
    passed = sum(1 for f in legal if f.status == "pass")
    ratio = passed / len(legal)
    return 40.0 * ratio, {"legal_total": len(legal), "legal_passed": passed}


def _advice_part(report: ComplianceReport) -> tuple[float, dict]:
    if not report.recommendations:
        return 20.0, {"advice_total": 0, "advice_passed": 0}
    passed = sum(1 for f in report.recommendations if f.status == "pass")
    ratio = passed / len(report.recommendations)
    return 20.0 * ratio, {"advice_total": len(report.recommendations),
                          "advice_passed": passed}


def _efficiency_part(plan: Plan) -> tuple[float, dict]:
    plot_area = plan.plot.width_ft * plan.plot.depth_ft
    if plot_area <= 0:
        return 0.0, {"circulation_ratio": 0.0}
    circ = 0.0
    for f in plan.floors:
        for r in f.rooms:
            if r.type in CIRCULATION_TYPES:
                circ += room_polygon(r).area
    ratio = circ / plot_area
    # Reward low-but-nonzero circulation. Ideal around 8-12% of plot.
    if ratio < 0.03:
        score = 6.0
    elif ratio <= 0.15:
        score = 10.0
    elif ratio <= 0.25:
        score = 7.0
    else:
        score = max(0.0, 10.0 - (ratio - 0.25) * 40)
    return score, {"circulation_ratio": round(ratio, 3)}


def _brief_part(plan: Plan, brief: Brief) -> tuple[float, dict]:
    types = {r.type for f in plan.floors for r in f.rooms}
    wants: list[tuple[bool, set[RoomType]]] = [
        (brief.needs_drawing_room, {RoomType.drawing_room}),
        (brief.needs_tv_lounge, {RoomType.tv_lounge}),
        (brief.needs_dining, {RoomType.dining}),
        (brief.needs_car_porch, {RoomType.car_porch}),
        (brief.needs_servant_quarter, {RoomType.servant_quarter}),
        (brief.needs_store, {RoomType.store}),
        (brief.needs_lawn, {RoomType.lawn}),
        (brief.needs_sehan, {RoomType.open_courtyard}),
        (brief.needs_prayer_room, {RoomType.prayer_room}),
    ]
    requested = 0
    satisfied = 0
    for needed, room_set in wants:
        if needed:
            requested += 1
            if room_set & types:
                satisfied += 1
    # Bedroom/bath counts.
    bedrooms = sum(1 for f in plan.floors for r in f.rooms
                   if r.type in {RoomType.bedroom, RoomType.master_bedroom})
    baths = sum(1 for f in plan.floors for r in f.rooms
                if r.type in {RoomType.bathroom, RoomType.attached_bath})
    requested += 2
    if bedrooms >= brief.bedrooms:
        satisfied += 1
    if baths >= brief.bathrooms:
        satisfied += 1
    ratio = satisfied / requested if requested else 1.0
    return 20.0 * ratio, {"brief_requested": requested, "brief_satisfied": satisfied,
                          "bedrooms_got": bedrooms, "baths_got": baths}


def _light_vent_part(plan: Plan) -> tuple[float, dict]:
    habitable: list[str] = []
    with_exterior: list[str] = []
    walls_by_room: dict[str, list] = {}
    for w in plan.walls:
        for rid in w.room_ids:
            walls_by_room.setdefault(str(rid), []).append(w)
    rooms_by_id = {str(r.id): r for f in plan.floors for r in f.rooms}
    for rid, r in rooms_by_id.items():
        if r.type not in HABITABLE_TYPES:
            continue
        habitable.append(rid)
        wls = walls_by_room.get(rid, [])
        if any(w.exterior for w in wls):
            with_exterior.append(rid)
            continue
        # Shared wall with open-air room counts as effectively exterior.
        for w in wls:
            others = [str(x) for x in w.room_ids if str(x) != rid]
            if any(rooms_by_id.get(o) and rooms_by_id[o].type in OPEN_AIR_TYPES
                   for o in others):
                with_exterior.append(rid)
                break
    if not habitable:
        return 10.0, {"habitable": 0, "habitable_with_light": 0}
    ratio = len(with_exterior) / len(habitable)
    return 10.0 * ratio, {"habitable": len(habitable),
                          "habitable_with_light": len(with_exterior)}


def score_plan(plan: Plan, report: ComplianceReport | None = None,
               brief: Brief | None = None) -> ScoreBreakdown:
    """Score `plan` out of 100.  If `report` is omitted it is computed here."""
    if report is None:
        report = check_plan(plan)
    if brief is None:
        brief = plan.meta.brief

    hr, hr_d = _hard_rules_part(report)
    ad, ad_d = _advice_part(report)
    ef, ef_d = _efficiency_part(plan)
    br, br_d = _brief_part(plan, brief)
    lv, lv_d = _light_vent_part(plan)

    details: dict[str, float] = {}
    for d in (hr_d, ad_d, ef_d, br_d, lv_d):
        details.update({k: float(v) for k, v in d.items()})

    return ScoreBreakdown(
        hard_rules=round(hr, 2), advice=round(ad, 2),
        efficiency=round(ef, 2), brief=round(br, 2),
        light_vent=round(lv, 2), details=details,
    )
