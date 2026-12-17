"""Load every sample plan from /plan_library and assert the facts documented
in /plan_library/README.md.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.geometry.shapes import (
    is_room_inside_plot,
    plot_polygon,
    room_polygon,
    rooms_overlap,
    shared_edge_length,
)
from app.geometry.walls import regenerate_walls
from app.models.plan import Plan, RoomType

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "plan_library"


def _load(name: str) -> Plan:
    return Plan.model_validate(json.loads((SAMPLES_DIR / name).read_text(encoding="utf-8")))


def _rooms(plan: Plan):
    return plan.floors[0].rooms


class TestSample01Clean:
    def test_has_twelve_rooms(self):
        plan = _load("sample_01_clean.json")
        assert len(_rooms(plan)) == 12

    def test_all_rooms_inside_plot(self):
        plan = _load("sample_01_clean.json")
        for r in _rooms(plan):
            assert is_room_inside_plot(r, plan.plot), f"{r.name} should be inside"

    def test_no_overlaps(self):
        plan = _load("sample_01_clean.json")
        rooms = _rooms(plan)
        for i, a in enumerate(rooms):
            for b in rooms[i + 1:]:
                assert rooms_overlap(a, b) == 0.0, (
                    f"unexpected overlap between {a.name} and {b.name}"
                )

    def test_rooms_fill_plot(self):
        # Sum of all room areas should equal the plot area (1125 sq ft).
        plan = _load("sample_01_clean.json")
        total = sum(room_polygon(r).area for r in _rooms(plan))
        assert total == pytest.approx(1125.0)

    def test_attached_bath_shares_edge_with_master(self):
        plan = _load("sample_01_clean.json")
        rooms = _rooms(plan)
        ab = next(r for r in rooms if r.type == RoomType.attached_bath)
        master = next(r for r in rooms if r.type == RoomType.master_bedroom)
        assert ab.attached_to == master.id
        assert shared_edge_length(ab, master) > 0.0


class TestSample02Clean:
    def test_has_courtyard(self):
        plan = _load("sample_02_clean.json")
        assert any(r.type == RoomType.open_courtyard for r in _rooms(plan))

    def test_all_rooms_inside_plot(self):
        plan = _load("sample_02_clean.json")
        for r in _rooms(plan):
            assert is_room_inside_plot(r, plan.plot), f"{r.name} should be inside"

    def test_no_overlaps(self):
        plan = _load("sample_02_clean.json")
        rooms = _rooms(plan)
        for i, a in enumerate(rooms):
            for b in rooms[i + 1:]:
                assert rooms_overlap(a, b) == 0.0


class TestSample03Overlap:
    def test_detects_overlap(self):
        plan = _load("sample_03_overlap.json")
        rooms = _rooms(plan)
        overlaps = [
            (a.name, b.name, rooms_overlap(a, b))
            for i, a in enumerate(rooms)
            for b in rooms[i + 1:]
            if rooms_overlap(a, b) > 0
        ]
        assert overlaps, "expected at least one overlap"
        # The documented overlap is 5×7 = 35 sq ft between kitchen and bedroom.
        assert any(abs(area - 35.0) < 0.01 for _, _, area in overlaps), overlaps


class TestSample04Outside:
    def test_detects_room_outside_plot(self):
        plan = _load("sample_04_outside.json")
        outside = [r for r in _rooms(plan) if not is_room_inside_plot(r, plan.plot)]
        assert len(outside) >= 1

    def test_outside_area(self):
        plan = _load("sample_04_outside.json")
        plot_shape = plot_polygon(plan.plot)
        bedroom = next(r for r in _rooms(plan) if "Bedroom" in r.name)
        rp = room_polygon(bedroom)
        outside_area = rp.difference(plot_shape).area
        # Bedroom is (20,40)-(30,50) = 100 sq ft.
        # It intersects the 25×45 plot in a 5×5 corner at (20,40)-(25,45) = 25 sq ft.
        # So the area outside the plot is 100 - 25 = 75 sq ft.
        assert outside_area == pytest.approx(75.0)


class TestSample05KitchenBath:
    def test_kitchen_shares_wall_with_bathroom(self):
        plan = _load("sample_05_kitchen_bath.json")
        rooms = _rooms(plan)
        kitchen = next(r for r in rooms if r.type == RoomType.kitchen)
        bath = next(r for r in rooms if r.type == RoomType.bathroom)
        length = shared_edge_length(kitchen, bath)
        # Shared wall at x=10 from y=12..22 → length 10.
        assert length == pytest.approx(10.0)

    def test_enclosed_bedroom_has_no_exterior_walls(self):
        plan = _load("sample_05_kitchen_bath.json")
        rooms = _rooms(plan)
        enclosed = next(r for r in rooms if "Enclosed" in r.name)
        walls = regenerate_walls(plan)
        exterior_for_enclosed = [
            w for w in walls if w.exterior and enclosed.id in w.room_ids
        ]
        assert exterior_for_enclosed == []
