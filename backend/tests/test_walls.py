"""Wall regeneration tests."""
from __future__ import annotations

from uuid import uuid4

from app.geometry.walls import opening_fits, regenerate_walls, wall_length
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
    Wall,
)


def _rect_room(name: str, x1: float, y1: float, x2: float, y2: float) -> Room:
    return Room(
        id=uuid4(),
        type=RoomType.other,
        name=name,
        polygon=Polygon(outer=[
            Point(x=x1, y=y1),
            Point(x=x2, y=y1),
            Point(x=x2, y=y2),
            Point(x=x1, y=y2),
        ]),
    )


def _plan_with(rooms: list[Room]) -> Plan:
    return Plan(
        meta=Meta(plan_id=uuid4(), brief=Brief()),
        plot=Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S),
        floors=[Floor(index=0, rooms=rooms)],
    )


class TestRegenerateWalls:
    def test_single_room_has_four_exterior_walls(self):
        # 10x10 rectangle → 4 edges, all exterior.
        plan = _plan_with([_rect_room("solo", 0, 0, 10, 10)])
        walls = regenerate_walls(plan)
        assert len(walls) == 4
        assert all(w.exterior for w in walls)
        assert all(len(w.room_ids) == 1 for w in walls)
        # Total perimeter 40 ft.
        assert sum(wall_length(w) for w in walls) == 40.0

    def test_two_adjacent_rooms_share_one_interior_wall(self):
        # a=(0,0)-(10,10), b=(10,0)-(20,10) share x=10 edge (len 10).
        # Each room has 4 edges; 1 is shared, so exterior = 3+3 = 6, interior = 1.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        plan = _plan_with([a, b])
        walls = regenerate_walls(plan)
        interior = [w for w in walls if not w.exterior]
        exterior = [w for w in walls if w.exterior]
        assert len(interior) == 1
        assert len(exterior) == 6
        # Interior wall length == 10
        assert wall_length(interior[0]) == 10.0
        # Interior wall has both room ids
        assert set(interior[0].room_ids) == {a.id, b.id}
        # Total perimeter = 2 * (10+10+10+10) / adjusted — 6 exterior edges of length 10 each = 60
        assert sum(wall_length(w) for w in exterior) == 60.0

    def test_three_rooms_in_a_row(self):
        # a | b | c, each 10x10, stacked along +x.
        # Shared interior walls: a-b (x=10, len 10) and b-c (x=20, len 10). → 2 interior.
        # Exterior edges: each room has 4 edges - its shared edges. a has 3, c has 3, b has 2 → 8 exterior.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        c = _rect_room("c", 20, 0, 30, 10)
        plan = _plan_with([a, b, c])
        walls = regenerate_walls(plan)
        interior = [w for w in walls if not w.exterior]
        exterior = [w for w in walls if w.exterior]
        assert len(interior) == 2
        assert len(exterior) == 8

    def test_partial_shared_edge_splits_exterior(self):
        # a=(0,0)-(10,10), b=(5,10)-(20,20).
        # They share a=north edge y=10 from x=5..10 with b's south edge x=5..10 → length 5.
        # a's north edge splits into: shared (5,10) + exterior (0..5) at y=10. → 1 interior + extra exterior piece.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 5, 10, 20, 20)
        plan = _plan_with([a, b])
        walls = regenerate_walls(plan)
        interior = [w for w in walls if not w.exterior]
        assert len(interior) == 1
        assert wall_length(interior[0]) == 5.0
        # Check the leftover exterior portion of a's north edge (0,10)-(5,10) exists.
        leftovers = [
            w for w in walls
            if w.exterior and a.id in w.room_ids
            and abs(w.a.y - 10) < 1e-6 and abs(w.b.y - 10) < 1e-6
        ]
        assert any(
            abs(wall_length(w) - 5.0) < 1e-6 for w in leftovers
        )

    def test_stable_uuids_across_regeneration(self):
        # Same plan regenerated twice → same wall UUIDs.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        plan = _plan_with([a, b])
        ids1 = sorted(str(w.id) for w in regenerate_walls(plan))
        ids2 = sorted(str(w.id) for w in regenerate_walls(plan))
        assert ids1 == ids2

    def test_enclosed_room_has_no_exterior_walls(self):
        # Inner room surrounded on all sides by other rooms.
        # Outer ring of 4 rooms around a (10,10)-(20,20) inner room.
        inner = _rect_room("inner", 10, 10, 20, 20)
        south = _rect_room("south", 0, 0, 30, 10)   # overlaps inner's south edge
        north = _rect_room("north", 0, 20, 30, 30)
        west = _rect_room("west", 0, 10, 10, 20)
        east = _rect_room("east", 20, 10, 30, 20)
        plan = _plan_with([inner, south, north, west, east])
        walls = regenerate_walls(plan)
        # Walls whose room_ids contains `inner`
        inner_walls = [w for w in walls if inner.id in w.room_ids]
        # All of inner's four edges should have been consumed as shared interior walls.
        inner_exterior = [w for w in inner_walls if w.exterior]
        assert inner_exterior == [], (
            f"enclosed inner room should have no exterior walls, got: {inner_exterior}"
        )


class TestOpeningFits:
    def _wall(self, length: float) -> Wall:
        return Wall(
            id=uuid4(),
            a=Point(x=0, y=0), b=Point(x=length, y=0),
            exterior=True, room_ids=[uuid4()],
        )

    def test_opening_fits_in_the_middle(self):
        # wall 10 ft, door 3 ft wide at offset 3.5 → ends at 6.5, margin 3.5 > 0.25 ✓
        assert opening_fits(self._wall(10.0), offset_ft=3.5, width_ft=3.0) is True

    def test_opening_too_close_to_start(self):
        # offset 0 < end_margin 0.25 → fails
        assert opening_fits(self._wall(10.0), offset_ft=0.0, width_ft=3.0) is False

    def test_opening_too_close_to_end(self):
        # wall 10 ft, door 3 ft at offset 7 → ends at 10, no margin → fails
        assert opening_fits(self._wall(10.0), offset_ft=7.0, width_ft=3.0) is False

    def test_opening_wider_than_wall(self):
        assert opening_fits(self._wall(3.0), offset_ft=0.5, width_ft=3.0) is False
