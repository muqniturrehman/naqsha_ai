"""Feature-extraction tests."""
from __future__ import annotations

from uuid import uuid4

import pytest

from app.library.features import (
    distance,
    features_from_brief,
    features_from_plan,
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


def _rect(name, type_, x1, y1, x2, y2, attached_to=None):
    return Room(
        id=uuid4(), type=type_, name=name,
        polygon=Polygon(outer=[
            Point(x=x1, y=y1), Point(x=x2, y=y1),
            Point(x=x2, y=y2), Point(x=x1, y=y2),
        ]),
        attached_to=attached_to,
    )


def _plan(rooms, facing=Facing.S, width=25.0, depth=45.0):
    return Plan(
        meta=Meta(plan_id=uuid4(), brief=Brief()),
        plot=Plot(width_ft=width, depth_ft=depth, facing=facing),
        floors=[Floor(index=0, rooms=rooms)],
    )


class TestExtractFromPlan:
    def test_counts_bedrooms_and_baths(self):
        rooms = [
            _rect("Bed1", RoomType.bedroom, 0, 0, 10, 10),
            _rect("Master", RoomType.master_bedroom, 10, 0, 20, 10),
            _rect("Bath", RoomType.bathroom, 0, 10, 5, 15),
            _rect("MBath", RoomType.attached_bath, 5, 10, 10, 15),
        ]
        f = features_from_plan(_plan(rooms))
        assert f.bedrooms == 2
        assert f.bathrooms == 2

    def test_booleans_detect_amenities(self):
        rooms = [
            _rect("Drawing", RoomType.drawing_room, 0, 0, 10, 10),
            _rect("Lounge", RoomType.tv_lounge, 10, 0, 20, 10),
            _rect("Porch", RoomType.car_porch, 0, 10, 10, 15),
            _rect("Sehan", RoomType.open_courtyard, 10, 10, 20, 20),
        ]
        f = features_from_plan(_plan(rooms))
        assert f.has_drawing_room
        assert f.has_tv_lounge
        assert f.has_car_porch
        assert f.has_sehan
        assert not f.has_servant_quarter

    def test_kitchen_position_classification(self):
        # Rear: kitchen centroid y > 2/3 of plot depth (45 * 0.667 = 30).
        rear_kitchen = _rect("K", RoomType.kitchen, 0, 35, 10, 45)
        f_rear = features_from_plan(_plan([rear_kitchen]))
        assert f_rear.kitchen_position == "rear"

        # Front: centroid y < 15.
        front_kitchen = _rect("K", RoomType.kitchen, 0, 0, 10, 10)
        f_front = features_from_plan(_plan([front_kitchen]))
        assert f_front.kitchen_position == "front"

        # Middle: between.
        middle_kitchen = _rect("K", RoomType.kitchen, 0, 18, 10, 25)
        f_middle = features_from_plan(_plan([middle_kitchen]))
        assert f_middle.kitchen_position == "middle"

    def test_facing_carries_through(self):
        f = features_from_plan(_plan([_rect("x", RoomType.bedroom, 0, 0, 1, 1)],
                                     facing=Facing.E))
        assert f.facing == "E"


class TestExtractFromBrief:
    def test_mirrors_brief_fields(self):
        brief = Brief(
            bedrooms=3, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=False,
            needs_car_porch=True, needs_servant_quarter=True,
        )
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.N)
        f = features_from_brief(brief, plot)
        assert f.bedrooms == 3
        assert f.bathrooms == 2
        assert f.has_drawing_room
        assert not f.has_tv_lounge
        assert f.has_car_porch
        assert f.has_servant_quarter
        assert f.facing == "N"
        assert f.plot_area_sqft == pytest.approx(1125.0)

    def test_sehan_and_kitchen_unknown(self):
        brief = Brief()
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
        f = features_from_brief(brief, plot)
        assert f.has_sehan is None
        assert f.kitchen_position is None
        assert f.covered_ratio is None


class TestDistance:
    def test_identical_is_zero(self):
        brief = Brief(bedrooms=3, bathrooms=2)
        plot = Plot(width_ft=25, depth_ft=45, facing=Facing.S)
        bf = features_from_brief(brief, plot)
        # Matching plan: same features.
        rooms = [
            _rect("Bed", RoomType.bedroom, 0, 0, 10, 10),
            _rect("M", RoomType.master_bedroom, 10, 0, 20, 10),
            _rect("Bed3", RoomType.bedroom, 0, 10, 10, 20),
            _rect("Bath", RoomType.bathroom, 10, 10, 15, 15),
            _rect("MBath", RoomType.attached_bath, 15, 10, 20, 15),
            _rect("Draw", RoomType.drawing_room, 0, 20, 10, 25),
            _rect("Lounge", RoomType.tv_lounge, 10, 20, 20, 25),
            _rect("Porch", RoomType.car_porch, 0, 25, 10, 30),
        ]
        pf = features_from_plan(_plan(rooms))
        # Brief default has needs_tv_lounge True, needs_servant_quarter False.
        # Plan has tv_lounge and no servant. Match.
        d = distance(bf, pf)
        # Non-brief-known fields (sehan, kitchen) are skipped. Should be 0.
        assert d == pytest.approx(0.0, abs=0.01)

    def test_bedroom_mismatch_dominates(self):
        plot = Plot(width_ft=25, depth_ft=45, facing=Facing.S)
        bf = features_from_brief(Brief(bedrooms=3), plot)
        # One plan matches bedrooms, another mismatches by 2.
        near = features_from_plan(_plan([
            _rect("B1", RoomType.bedroom, 0, 0, 10, 10),
            _rect("B2", RoomType.bedroom, 10, 0, 20, 10),
            _rect("M", RoomType.master_bedroom, 0, 10, 10, 20),
        ]))
        far = features_from_plan(_plan([
            _rect("B1", RoomType.bedroom, 0, 0, 10, 10),
        ]))
        assert distance(bf, near) < distance(bf, far)

    def test_facing_mismatch_adds_distance(self):
        plot = Plot(width_ft=25, depth_ft=45, facing=Facing.S)
        bf = features_from_brief(Brief(bedrooms=2), plot)
        same = features_from_plan(_plan(
            [_rect("B", RoomType.bedroom, 0, 0, 10, 10),
             _rect("M", RoomType.master_bedroom, 10, 0, 20, 10)],
            facing=Facing.S,
        ))
        other = features_from_plan(_plan(
            [_rect("B", RoomType.bedroom, 0, 0, 10, 10),
             _rect("M", RoomType.master_bedroom, 10, 0, 20, 10)],
            facing=Facing.N,
        ))
        assert distance(bf, same) < distance(bf, other)
