"""Evaluator scoring tests."""
from __future__ import annotations

from uuid import uuid4

from app.ai.evaluator import score_plan
from app.geometry.walls import regenerate_walls
from app.library.retrieval import load_library
from app.models.plan import (
    Brief,
    Facing,
    Floor,
    Meta,
    Plan,
    Plot,
    Point,
    Polygon,
    Room,
    RoomType,
)


def _trivial_plan() -> Plan:
    """A minimal valid plan: one bedroom filling the plot."""
    return Plan(
        meta=Meta(plan_id=uuid4(), brief=Brief(bedrooms=1)),
        plot=Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S),
        floors=[Floor(index=0, rooms=[
            Room(id=uuid4(), type=RoomType.bedroom, name="Bed",
                 polygon=Polygon(outer=[
                     Point(x=0, y=0), Point(x=25, y=0),
                     Point(x=25, y=45), Point(x=0, y=45),
                 ])),
        ])],
    )


class TestScorePlan:
    def test_library_plan_scores_well(self):
        lp = load_library()[0]
        sb = score_plan(lp.plan)
        # Library plans pass all verified bylaw rules and most advice.
        # Full score of 100 is achievable; 40 points for hard rules is always there.
        assert sb.hard_rules == 40.0
        assert sb.total >= 60.0, f"library plan unexpectedly low: {sb.as_dict()}"

    def test_breakdown_components_sum(self):
        lp = load_library()[0]
        sb = score_plan(lp.plan)
        assert sb.total == round(
            sb.hard_rules + sb.advice + sb.efficiency
            + sb.brief + sb.light_vent, 2,
        )

    def test_trivial_plan_lower_brief_score(self):
        plan = _trivial_plan()
        plan.walls = regenerate_walls(plan)
        sb = score_plan(plan)
        # Only 1 bedroom, no drawing/car-porch — brief satisfaction is poor.
        assert sb.brief < 20.0

    def test_details_include_key_metrics(self):
        lp = load_library()[0]
        d = score_plan(lp.plan).as_dict()
        for key in ("legal_total", "legal_passed", "advice_total",
                    "advice_passed", "circulation_ratio",
                    "brief_requested", "brief_satisfied",
                    "habitable", "habitable_with_light"):
            assert key in d
