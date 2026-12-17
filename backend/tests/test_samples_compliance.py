"""Run the full rule engine against every sample plan and assert the
expected key failures documented in /plan_library/README.md.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.engine import check_plan
from app.models.plan import Plan
from tests._openings_helper import (
    add_standard_openings_sample_01,
    add_standard_openings_sample_02,
)

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "plan_library"


def _load(name: str) -> Plan:
    return Plan.model_validate(json.loads((SAMPLES_DIR / name).read_text(encoding="utf-8")))


def _fail_ids(findings) -> set[str]:
    return {f.rule_id for f in findings if f.status == "fail"}


# ---------- Sample 01: clean, with openings added ----------

class TestSample01:
    """With the standard openings fixture, sample_01 should satisfy every
    verified bylaw and every advice rule.  Front/rear setback (provisional)
    still fails because the design fills the plot edge-to-edge.
    """

    def test_is_legally_compliant_with_openings(self):
        plan = add_standard_openings_sample_01(_load("sample_01_clean.json"))
        report = check_plan(plan)
        assert report.is_legally_compliant, (
            "sample_01 (with openings) should pass every verified bylaw; "
            f"verified fails: "
            f"{[f.rule_id for f in report.legal if f.status == 'fail' and not f.provisional]}"
        )

    def test_no_advice_failures_with_openings(self):
        plan = add_standard_openings_sample_01(_load("sample_01_clean.json"))
        report = check_plan(plan)
        assert _fail_ids(report.recommendations) == set(), (
            "sample_01 (with openings) should pass every advice rule; "
            f"got failures: {sorted(_fail_ids(report.recommendations))}"
        )

    def test_provisional_setbacks_fail(self):
        """Documents that strict-with-provisional reading still fails:
        the layout fills the plot to its edges, so front and rear setbacks
        (both provisional) fail.
        """
        plan = add_standard_openings_sample_01(_load("sample_01_clean.json"))
        report = check_plan(plan)
        assert not report.is_legally_compliant_including_provisional
        provisional_fails = {
            f.rule_id for f in report.legal
            if f.status == "fail" and f.provisional
        }
        assert "lda.front_setback_min_5marla" in provisional_fails
        assert "lda.rear_setback_min_5marla" in provisional_fails


# ---------- Sample 02: clean geometry, two known design issues ----------

class TestSample02:
    """Sample 02 has two known layout problems that the checker must flag:
    the kitchen shares a wall with the master bath, and bedroom 2 is only
    7 ft wide.
    """

    def test_kitchen_wall_adjacent_to_bath_fails(self):
        plan = add_standard_openings_sample_02(_load("sample_02_clean.json"))
        report = check_plan(plan)
        assert "advice.kitchen_not_wall_adjacent_to_bath" in _fail_ids(report.recommendations)

    def test_bedroom_2_width_fails(self):
        plan = add_standard_openings_sample_02(_load("sample_02_clean.json"))
        report = check_plan(plan)
        assert "advice.min_bedroom_width" in _fail_ids(report.recommendations)

    def test_verified_bylaws_pass(self):
        """Overlaps and inside-plot (the only verified bylaw rules) pass."""
        plan = add_standard_openings_sample_02(_load("sample_02_clean.json"))
        report = check_plan(plan)
        verified_fails = {
            f.rule_id for f in report.legal
            if f.status == "fail" and not f.provisional
        }
        assert verified_fails == set()


# ---------- Sample 03: deliberate overlap ----------

class TestSample03:
    def test_overlap_rule_fails(self):
        report = check_plan(_load("sample_03_overlap.json"))
        assert "lda.rooms_do_not_overlap" in _fail_ids(report.legal)

    def test_inside_plot_still_passes(self):
        # Both rooms are inside the plot; only the overlap is broken.
        report = check_plan(_load("sample_03_overlap.json"))
        passed_ids = {f.rule_id for f in report.legal if f.status == "pass"}
        assert "lda.rooms_inside_plot_5marla" in passed_ids

    def test_is_not_legally_compliant(self):
        report = check_plan(_load("sample_03_overlap.json"))
        assert report.is_legally_compliant is False


# ---------- Sample 04: deliberate room outside plot ----------

class TestSample04:
    def test_inside_plot_fails(self):
        report = check_plan(_load("sample_04_outside.json"))
        assert "lda.rooms_inside_plot_5marla" in _fail_ids(report.legal)

    def test_no_overlap(self):
        # Rooms do not overlap, only one is outside the plot.
        report = check_plan(_load("sample_04_outside.json"))
        passed_ids = {f.rule_id for f in report.legal if f.status == "pass"}
        assert "lda.rooms_do_not_overlap" in passed_ids

    def test_is_not_legally_compliant(self):
        report = check_plan(_load("sample_04_outside.json"))
        assert report.is_legally_compliant is False


# ---------- Sample 05: kitchen next to bath + fully-enclosed bedroom ----------

class TestSample05:
    def test_kitchen_wall_adjacent_to_bath_fails(self):
        report = check_plan(_load("sample_05_kitchen_bath.json"))
        assert "advice.kitchen_not_wall_adjacent_to_bath" in _fail_ids(report.recommendations)

    def test_enclosed_bedroom_has_no_exterior_window(self):
        report = check_plan(_load("sample_05_kitchen_bath.json"))
        fail = next(
            (f for f in report.recommendations
             if f.rule_id == "advice.bedroom_has_exterior_window"
             and f.status == "fail"),
            None,
        )
        assert fail is not None, "expected bedroom-has-exterior-window to fail"
        # The enclosed bedroom's room id should be in the affected list.
        enclosed_bedroom_id = "05000007-0000-0000-0000-000000000000"
        assert enclosed_bedroom_id in fail.affected.get("room_ids", [])

    def test_verified_bylaws_pass(self):
        # Geometry is valid (no overlaps, inside plot).
        report = check_plan(_load("sample_05_kitchen_bath.json"))
        verified_fails = {
            f.rule_id for f in report.legal
            if f.status == "fail" and not f.provisional
        }
        assert verified_fails == set()
