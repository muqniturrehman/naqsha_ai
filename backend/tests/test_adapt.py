"""Template-adaptation tests."""
from __future__ import annotations

import pytest

from app.geometry.shapes import room_polygon
from app.geometry.walls import regenerate_walls
from app.library.adapt import AdaptationError, adapt_to_plot
from app.library.retrieval import load_library


def _load(name: str):
    for lp in load_library():
        if lp.path.name == name:
            return lp.plan
    raise AssertionError(f"{name} not in library")


class TestAdaptToPlot:
    def test_identity(self):
        plan = _load("lib_01_s_3bed_east_kitchen.json")
        same = adapt_to_plot(plan, 25.0, 45.0)
        assert same.plot.width_ft == 25.0 and same.plot.depth_ft == 45.0
        # Every room's area unchanged.
        for r1, r2 in zip(
            (r for f in plan.floors for r in f.rooms),
            (r for f in same.floors for r in f.rooms),
            strict=True,
        ):
            assert room_polygon(r2).area == pytest.approx(room_polygon(r1).area)

    def test_small_stretch_within_15pct(self):
        plan = _load("lib_01_s_3bed_east_kitchen.json")
        # +10% width, -5% depth — within ±15%.
        adapted = adapt_to_plot(plan, 27.5, 42.75)
        assert adapted.plot.width_ft == 27.5
        assert adapted.plot.depth_ft == 42.75
        # Rooms should fill the new plot (CoveredArea scales proportionally).
        total_old = sum(room_polygon(r).area for f in plan.floors for r in f.rooms)
        total_new = sum(room_polygon(r).area for f in adapted.floors for r in f.rooms)
        expected_new = total_old * (27.5 / 25.0) * (42.75 / 45.0)
        assert total_new == pytest.approx(expected_new, rel=1e-6)

    def test_rejects_too_wide(self):
        plan = _load("lib_01_s_3bed_east_kitchen.json")
        with pytest.raises(AdaptationError, match="width scale"):
            adapt_to_plot(plan, 30.0, 45.0)  # +20% on width

    def test_rejects_too_deep(self):
        plan = _load("lib_01_s_3bed_east_kitchen.json")
        with pytest.raises(AdaptationError, match="depth scale"):
            adapt_to_plot(plan, 25.0, 55.0)  # +22% on depth

    def test_rejects_non_positive(self):
        plan = _load("lib_01_s_3bed_east_kitchen.json")
        with pytest.raises(AdaptationError, match="must be positive"):
            adapt_to_plot(plan, 0.0, 45.0)

    def test_adapted_plan_still_passes_geometry(self):
        """After adapting, wall regeneration should still succeed and the plan
        should still be valid (no overlaps, rooms inside new plot)."""
        from app.checks.registry import run_check
        from app.models.rule import AppliesTo, Rule, RuleKind

        plan = _load("lib_01_s_3bed_east_kitchen.json")
        adapted = adapt_to_plot(plan, 27.0, 44.0)

        # Walls regenerate without error on the scaled plan.
        regenerate_walls(adapted)

        overlap_rule = Rule(
            id="x", title="x", kind=RuleKind.bylaw,
            applies_to=AppliesTo(), check_type="overlap_none",
            verified=True,
        )
        findings = run_check(overlap_rule, adapted)
        assert findings[0].status == "pass"

        inside_rule = Rule(
            id="y", title="y", kind=RuleKind.bylaw,
            applies_to=AppliesTo(), check_type="inside_buildable_area",
            verified=True,
        )
        findings = run_check(inside_rule, adapted)
        assert findings[0].status == "pass"

    def test_drops_walls_and_openings(self):
        """Adaptation invalidates the wall list; caller must regenerate."""
        plan = _load("lib_01_s_3bed_east_kitchen.json")
        plan_with_walls = plan.model_copy(update={"walls": regenerate_walls(plan)})
        assert plan_with_walls.walls  # sanity
        adapted = adapt_to_plot(plan_with_walls, 26.0, 44.0)
        assert adapted.walls == []
        assert adapted.openings == []
