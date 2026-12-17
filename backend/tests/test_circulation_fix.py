"""Regression tests for the circulation bug (eval: 30/30 briefs failed
`advice.circulation_reachable_from_entrance`).

Root cause: the default door placer skipped the room holding the entrance
door (so the drawing room had no inner door), never put doors on
passage<->passage or room<->sehan walls, and the 2-bed rear-kitchen library
template boxed the kitchen in behind bedrooms.
"""
from __future__ import annotations

import pytest

from app.engine import check_plan
from app.geometry.openings import FORBIDDEN_DOOR_PAIRS, place_default_openings
from app.geometry.walls import regenerate_walls
from app.library.retrieval import load_library
from app.models.plan import RoomType
from app.rules.loader import load_rules

LIB = load_library()


def _finding(report, rule_id):
    for f in report.legal + report.recommendations:
        if f.rule_id == rule_id:
            return f
    raise AssertionError(rule_id)


@pytest.mark.parametrize("lp", LIB, ids=lambda lp: lp.path.stem)
def test_every_library_plan_is_walkable_from_entrance(lp):
    plan = lp.plan.model_copy(deep=True)
    plan.walls = regenerate_walls(plan)
    plan.openings = place_default_openings(plan)
    report = check_plan(plan)
    f = _finding(report, "advice.circulation_reachable_from_entrance")
    assert f.status == "pass", f.message
    # The fix must not trade one failure for another.
    for rid in ("advice.no_bedroom_door_into_kitchen",
                "advice.kitchen_not_door_adjacent_to_drawing",
                "advice.drawing_room_near_entrance"):
        assert _finding(report, rid).status != "fail", rid


def test_forbidden_pairs_match_yaml_rules():
    """The placer's no-door pairs mirror the YAML `rooms_not_door_adjacent` rules."""
    yaml_pairs = set()
    for r in load_rules():
        if r.check_type == "rooms_not_door_adjacent":
            for a in r.params["types_a"]:
                for b in r.params["types_b"]:
                    yaml_pairs.add(frozenset({RoomType(a), RoomType(b)}))
    assert yaml_pairs == FORBIDDEN_DOOR_PAIRS
