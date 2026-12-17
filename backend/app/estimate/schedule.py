"""Room-by-room area schedule with plot coverage and FAR.

Coverage and FAR are measured with the same `covered_area` helper the
LDA rules use, and the limits are read from the YAML rules (never typed
in here), so the schedule can never disagree with the compliance report.
"""
from __future__ import annotations

from pydantic import BaseModel

from ..geometry.shapes import covered_area, room_area, room_polygon
from ..geometry.units import ft_to_ft_in, sq_ft_to_marla
from ..models.plan import Plan
from ..rules.loader import load_rules, rule_applies

OPEN_AIR = {"lawn", "open_courtyard", "car_porch"}


class ScheduleRow(BaseModel):
    room_id: str
    name: str
    type: str
    floor: int
    width_ft: float
    depth_ft: float
    size_ft_in: str          # e.g. 12'-0" x 10'-6"
    area_sqft: float
    pct_of_plot: float
    covered: bool            # counts toward ground coverage


class RuleLimit(BaseModel):
    rule_id: str
    limit: float
    provisional: bool
    clause: str | None = None


class AreaSchedule(BaseModel):
    rows: list[ScheduleRow]
    plot_area_sqft: float
    plot_marla: float
    total_room_area_sqft: float
    covered_area_sqft: float         # ground floor, LDA covered-area basis
    total_covered_sqft: float        # all floors
    coverage_pct: float
    far: float
    coverage_limit: RuleLimit | None = None
    far_limit: RuleLimit | None = None


def _limit(plan: Plan, check_type: str, key: str) -> RuleLimit | None:
    plot_marla = sq_ft_to_marla(plan.plot.width_ft * plan.plot.depth_ft)
    for r in load_rules():
        if r.check_type != check_type:
            continue
        auth = getattr(plan.plot.authority, "value", plan.plot.authority)
        if rule_applies(r, authority=auth, plot_size_marla=plot_marla) and key in r.params:
            return RuleLimit(rule_id=r.id, limit=float(r.params[key]),
                             provisional=not r.verified, clause=r.clause)
    return None


def area_schedule(plan: Plan) -> AreaSchedule:
    plot_area = plan.plot.width_ft * plan.plot.depth_ft
    rows: list[ScheduleRow] = []
    for f in plan.floors:
        for r in f.rooms:
            minx, miny, maxx, maxy = room_polygon(r).bounds
            w, d = maxx - minx, maxy - miny
            a = room_area(r)
            rows.append(ScheduleRow(
                room_id=str(r.id), name=r.name, type=r.type.value, floor=f.index,
                width_ft=round(w, 3), depth_ft=round(d, 3),
                size_ft_in=f"{ft_to_ft_in(w)} x {ft_to_ft_in(d)}",
                area_sqft=round(a, 1),
                pct_of_plot=round(100 * a / plot_area, 1) if plot_area else 0.0,
                covered=r.type.value not in OPEN_AIR,
            ))
    rows.sort(key=lambda x: (x.floor, -x.area_sqft))
    ground = covered_area(plan, floor_index=0)
    total = sum(covered_area(plan, floor_index=f.index) for f in plan.floors)
    return AreaSchedule(
        rows=rows,
        plot_area_sqft=round(plot_area, 1),
        plot_marla=round(sq_ft_to_marla(plot_area), 2),
        total_room_area_sqft=round(sum(r.area_sqft for r in rows), 1),
        covered_area_sqft=round(ground, 1),
        total_covered_sqft=round(total, 1),
        coverage_pct=round(100 * ground / plot_area, 1) if plot_area else 0.0,
        far=round(total / plot_area, 2) if plot_area else 0.0,
        coverage_limit=_limit(plan, "ground_coverage_max", "max_pct"),
        far_limit=_limit(plan, "far_max", "max_ratio"),
    )
