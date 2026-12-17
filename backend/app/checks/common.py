"""Helpers shared by every check function."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from shapely.geometry import LineString

from ..geometry.walls import regenerate_walls
from ..models.compliance import Finding
from ..models.plan import Opening, Plan, Room, Wall
from ..models.rule import Rule

# Room types treated as "open air" for light/ventilation purposes.
OPEN_AIR_TYPES = frozenset({"open_courtyard", "lawn"})


def ensure_walls(plan: Plan) -> Plan:
    """Return a plan with walls populated (regenerated if the list is empty)."""
    if plan.walls:
        return plan
    return plan.model_copy(update={"walls": regenerate_walls(plan)})


def all_rooms(plan: Plan) -> list[Room]:
    return [r for f in plan.floors for r in f.rooms]


def room_by_id(plan: Plan) -> dict[UUID, Room]:
    return {r.id: r for r in all_rooms(plan)}


def wall_by_id(plan: Plan) -> dict[UUID, Wall]:
    return {w.id: w for w in plan.walls}


def openings_on_room(plan: Plan, room_id: UUID) -> list[Opening]:
    """All openings whose wall touches the given room."""
    walls = wall_by_id(plan)
    out: list[Opening] = []
    for op in plan.openings:
        w = walls.get(op.wall_id)
        if w is None:
            continue
        if room_id in w.room_ids:
            out.append(op)
    return out


def wall_is_exterior_from(wall: Wall, room_id: UUID, rooms: dict[UUID, Room]) -> bool:
    """True iff `wall` faces outside air from this room's perspective.

    "Outside air" means the plot boundary (wall.exterior) OR a shared wall
    with an open-air room (open_courtyard / lawn).
    """
    if wall.exterior:
        return True
    others = [rid for rid in wall.room_ids if rid != room_id]
    for rid in others:
        other = rooms.get(rid)
        if other is not None and other.type.value in OPEN_AIR_TYPES:
            return True
    return False


def finding(
    rule: Rule,
    status: str,
    message: str,
    *,
    measured: Any = None,
    limit: Any = None,
    affected: dict[str, list[str]] | None = None,
    fix_hint: str | None = None,
) -> Finding:
    """Build a Finding.  Uses the rule's own fix_hint if none is supplied."""
    hint = fix_hint if fix_hint is not None else rule.fix_hint
    # Simple {measured} / {limit} / {required} placeholder substitution.
    if hint and ("{" in hint):
        try:
            hint = hint.format(
                measured=_fmt(measured),
                limit=_fmt(limit),
                required=_fmt(limit),
            )
        except (KeyError, IndexError):
            pass
    return Finding(
        rule_id=rule.id,
        rule_title=rule.title,
        kind=rule.kind.value,
        severity=rule.severity.value,
        status=status,
        provisional=not rule.verified,
        measured=measured,
        limit=limit,
        unit=rule.unit,
        affected=affected or {},
        message=message,
        fix_hint=hint,
        clause=rule.clause,
    )


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.2f}"
    return "" if v is None else str(v)


# ---- Opening geometry ----

def opening_on_wall_segment(op: Opening, wall: Wall) -> LineString | None:
    """Return the Shapely LineString of the opening along its wall, or None
    if the opening does not fit on the wall.
    """
    dx = wall.b.x - wall.a.x
    dy = wall.b.y - wall.a.y
    L = (dx * dx + dy * dy) ** 0.5
    if L < 1e-9:
        return None
    if op.offset_ft < 0 or op.offset_ft + op.width_ft > L + 1e-6:
        return None
    ux, uy = dx / L, dy / L
    start = (wall.a.x + ux * op.offset_ft, wall.a.y + uy * op.offset_ft)
    end = (
        wall.a.x + ux * (op.offset_ft + op.width_ft),
        wall.a.y + uy * (op.offset_ft + op.width_ft),
    )
    return LineString([start, end])


def rooms_matching(plan: Plan, types: Iterable[str] | None) -> list[Room]:
    if not types:
        return all_rooms(plan)
    tset = set(types)
    return [r for r in all_rooms(plan) if r.type.value in tset]
