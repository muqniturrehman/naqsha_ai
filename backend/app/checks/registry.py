"""Map rule check_type strings to their Python implementation.

Adding a rule of an existing check_type requires only YAML.
Adding a new check_type requires writing one function and registering it here.
"""
from __future__ import annotations

from collections.abc import Callable

from ..models.compliance import Finding
from ..models.plan import Plan
from ..models.rule import Rule
from . import checks

CheckFn = Callable[[Plan, Rule], list[Finding]]


REGISTRY: dict[str, CheckFn] = {
    # Plot-level
    "setback_min":              checks.check_setback_min,
    "ground_coverage_max":      checks.check_ground_coverage_max,
    "far_max":                  checks.check_far_max,
    "height_max":               checks.check_height_max,
    "boundary_wall_height_max": checks.check_boundary_wall_height_max,

    # Room-level
    "room_min_area":            checks.check_room_min_area,
    "room_min_width":           checks.check_room_min_width,
    "overlap_none":             checks.check_overlap_none,
    "inside_buildable_area":    checks.check_inside_buildable_area,

    # Openings / habitability
    "room_has_exterior_window":   checks.check_room_has_exterior_window,
    "room_ventilator_or_window":  checks.check_room_ventilator_or_window,
    "room_window_area_ratio":     checks.check_room_window_area_ratio,

    # Adjacency
    "rooms_not_adjacent":          checks.check_rooms_not_adjacent,
    "rooms_not_door_adjacent":     checks.check_rooms_not_door_adjacent,
    "room_has_attached":           checks.check_room_has_attached,

    # Circulation
    "circulation_reachable":       checks.check_circulation_reachable,
    "room_near_entrance":          checks.check_room_near_entrance,
    "stair_min_width":             checks.check_stair_min_width,

    # Parking
    "parking_present":             checks.check_parking_present,

    # Stubs
    "privacy_no_direct_sightline": checks.check_privacy_no_direct_sightline,
}


def run_check(rule: Rule, plan: Plan) -> list[Finding]:
    fn = REGISTRY.get(rule.check_type)
    if fn is None:
        raise KeyError(
            f"no implementation registered for check_type '{rule.check_type}' "
            f"(rule {rule.id})"
        )
    return fn(plan, rule)


def known_check_types() -> set[str]:
    return set(REGISTRY.keys())
