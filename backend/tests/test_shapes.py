"""Geometry primitive tests (area, centroid, width, overlap, shared edges,
buildable area, covered area).  Hand-calculated expected values are in the
comments next to each assertion.
"""
from __future__ import annotations

from uuid import uuid4

import pytest

from app.geometry.shapes import (
    buildable_area,
    covered_area,
    is_room_inside_plot,
    plot_polygon,
    room_area,
    room_centroid,
    room_width,
    rooms_overlap,
    shared_edge_length,
)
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


def _rect_room(
    name: str, x1: float, y1: float, x2: float, y2: float,
    room_type: RoomType = RoomType.other,
) -> Room:
    """Axis-aligned rectangle, CCW outer ring."""
    return Room(
        id=uuid4(),
        type=room_type,
        name=name,
        polygon=Polygon(outer=[
            Point(x=x1, y=y1),
            Point(x=x2, y=y1),
            Point(x=x2, y=y2),
            Point(x=x1, y=y2),
        ]),
    )


def _plan(plot: Plot, rooms: list[Room]) -> Plan:
    return Plan(
        meta=Meta(plan_id=uuid4(), brief=Brief()),
        plot=plot,
        floors=[Floor(index=0, rooms=rooms)],
    )


class TestRoomPrimitives:
    def test_area_of_10x15(self):
        # 10 * 15 = 150 sq ft
        r = _rect_room("r", 0, 0, 10, 15)
        assert room_area(r) == pytest.approx(150.0)

    def test_centroid_of_rectangle(self):
        # centroid of (0,0)-(10,20) rectangle is (5, 10)
        r = _rect_room("r", 0, 0, 10, 20)
        c = room_centroid(r)
        assert c.x == pytest.approx(5.0)
        assert c.y == pytest.approx(10.0)

    def test_width_shortest_side(self):
        # 10 x 15 rectangle — shortest side is 10
        r = _rect_room("r", 0, 0, 10, 15)
        assert room_width(r) == pytest.approx(10.0)

    def test_width_square(self):
        # 12 x 12 square — shortest side is 12
        r = _rect_room("r", 0, 0, 12, 12)
        assert room_width(r) == pytest.approx(12.0)


class TestOverlap:
    def test_adjacent_no_overlap(self):
        # Two rooms share an edge but do not overlap.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        assert rooms_overlap(a, b) == 0.0

    def test_partial_overlap(self):
        # a=(0,0)-(10,10), b=(5,5)-(15,15) → overlap (5,5)-(10,10) = 25 sq ft
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 5, 5, 15, 15)
        assert rooms_overlap(a, b) == pytest.approx(25.0)

    def test_disjoint(self):
        a = _rect_room("a", 0, 0, 5, 5)
        b = _rect_room("b", 10, 10, 15, 15)
        assert rooms_overlap(a, b) == 0.0


class TestSharedEdge:
    def test_adjacent_rooms_share_full_edge(self):
        # Vertical shared edge at x=10 from y=0 to y=10 → length 10.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        assert shared_edge_length(a, b) == pytest.approx(10.0)

    def test_partial_shared_edge(self):
        # a's north edge y=10 from x=0 to 10; b's south edge y=10 from x=5 to 20.
        # Overlap: x=5..10 → length 5.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 5, 10, 20, 20)
        assert shared_edge_length(a, b) == pytest.approx(5.0)

    def test_corner_touch_is_zero(self):
        # a=(0,0)-(10,10), b=(10,10)-(20,20) → touch only at (10,10)
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 10, 20, 20)
        assert shared_edge_length(a, b) == 0.0

    def test_disjoint(self):
        a = _rect_room("a", 0, 0, 5, 5)
        b = _rect_room("b", 10, 10, 15, 15)
        assert shared_edge_length(a, b) == 0.0


class TestPlotAndBuildable:
    def test_plot_polygon_area(self):
        # 25 x 45 plot → 1125 sq ft
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        assert plot_polygon(plot).area == pytest.approx(1125.0)

    def test_buildable_with_front_setback(self):
        # 25 x 45 with 5 ft front setback → inner 25 x 40 = 1000 sq ft
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        area = buildable_area(plot, front_setback=5.0).area
        assert area == pytest.approx(1000.0)

    def test_buildable_four_sided(self):
        # 25 x 45 with 5 ft front, 4 ft rear, 2 ft each side
        # → inner (25-2-2) x (45-5-4) = 21 x 36 = 756 sq ft
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        area = buildable_area(
            plot, front_setback=5.0, rear_setback=4.0,
            left_setback=2.0, right_setback=2.0,
        ).area
        assert area == pytest.approx(21.0 * 36.0)

    def test_buildable_empty_when_oversized_setback(self):
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        assert buildable_area(plot, front_setback=50.0).is_empty or \
            buildable_area(plot, front_setback=50.0).area == 0.0


class TestIsInsidePlot:
    def test_inside(self):
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        r = _rect_room("inside", 1, 1, 10, 10)
        assert is_room_inside_plot(r, plot) is True

    def test_on_boundary_is_inside(self):
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        r = _rect_room("corner", 0, 0, 25, 10)
        assert is_room_inside_plot(r, plot) is True

    def test_partially_outside(self):
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        # (20,40)-(30,50) → 10×10 = 100 sq ft, half outside plot
        r = _rect_room("spill", 20, 40, 30, 50)
        assert is_room_inside_plot(r, plot) is False


class TestCoveredArea:
    def test_excludes_lawn_and_sehan_by_default(self):
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        # Two rooms totalling 100 + 50 sq ft; one of them is a lawn (excluded).
        bedroom = _rect_room("bed", 0, 0, 10, 10, RoomType.bedroom)   # 100
        lawn = _rect_room("lawn", 10, 0, 15, 10, RoomType.lawn)        # 50 (excluded)
        plan = _plan(plot, [bedroom, lawn])
        # bedroom only → 100 sq ft
        assert covered_area(plan) == pytest.approx(100.0)

    def test_includes_all_when_overridden(self):
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        bedroom = _rect_room("bed", 0, 0, 10, 10, RoomType.bedroom)
        lawn = _rect_room("lawn", 10, 0, 15, 10, RoomType.lawn)
        plan = _plan(plot, [bedroom, lawn])
        # excluded_types=() → both count → 150 sq ft
        assert covered_area(plan, excluded_types=()) == pytest.approx(150.0)

    def test_union_avoids_double_counting(self):
        # Two adjacent rooms share no area; union area == sum
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        a = _rect_room("a", 0, 0, 10, 10, RoomType.bedroom)  # 100
        b = _rect_room("b", 10, 0, 20, 10, RoomType.bedroom)  # 100
        plan = _plan(plot, [a, b])
        assert covered_area(plan) == pytest.approx(200.0)
