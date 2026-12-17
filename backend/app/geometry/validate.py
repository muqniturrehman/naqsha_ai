"""Polygon- and plan-level geometric validators.

These run before the rule checker to reject malformed geometry up front
(self-intersecting polygons, zero-area rooms, non-closed outlines).
"""
from __future__ import annotations

from shapely.geometry import Polygon as ShPoly
from shapely.validation import explain_validity

from ..models.plan import Plan, Polygon, Room


def to_shapely(polygon: Polygon) -> ShPoly:
    outer = [(p.x, p.y) for p in polygon.outer]
    holes = [[(p.x, p.y) for p in h] for h in polygon.holes]
    return ShPoly(outer, holes)


def validate_polygon(polygon: Polygon) -> list[str]:
    """Return a list of human-readable errors (empty if valid)."""
    errors: list[str] = []
    if len(polygon.outer) < 3:
        errors.append("polygon must have at least 3 points")
        return errors
    try:
        sp = to_shapely(polygon)
    except Exception as e:  # pragma: no cover
        errors.append(f"could not build Shapely polygon: {e}")
        return errors
    if not sp.is_valid:
        errors.append(f"polygon invalid: {explain_validity(sp)}")
    if sp.area <= 0:
        errors.append("polygon has zero or negative area")
    return errors


def validate_room(room: Room) -> list[str]:
    return [f"room '{room.name}': {e}" for e in validate_polygon(room.polygon)]


def validate_plan_geometry(plan: Plan) -> list[str]:
    """Only pure-geometry checks.  Bylaw/advice rules live in app.checks."""
    errors: list[str] = []
    for floor in plan.floors:
        for r in floor.rooms:
            errors.extend(validate_room(r))
    return errors
