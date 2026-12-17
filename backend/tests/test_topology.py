"""Room-adjacency graph tests."""
from __future__ import annotations

from uuid import uuid4

from app.geometry.topology import door_adjacency, reachable_from, rooms_adjacency
from app.geometry.walls import regenerate_walls
from app.models.plan import (
    Brief,
    Facing,
    Floor,
    Meta,
    Opening,
    OpeningType,
    Plan,
    Plot,
    Point,
    Polygon,
    Room,
    RoomType,
)


def _rect_room(name: str, x1: float, y1: float, x2: float, y2: float) -> Room:
    return Room(
        id=uuid4(), type=RoomType.other, name=name,
        polygon=Polygon(outer=[
            Point(x=x1, y=y1), Point(x=x2, y=y1),
            Point(x=x2, y=y2), Point(x=x1, y=y2),
        ]),
    )


def _plan_with(rooms: list[Room]) -> Plan:
    return Plan(
        meta=Meta(plan_id=uuid4(), brief=Brief()),
        plot=Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S),
        floors=[Floor(index=0, rooms=rooms)],
    )


class TestRoomsAdjacency:
    def test_three_rooms_in_a_row(self):
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        c = _rect_room("c", 20, 0, 30, 10)
        plan = _plan_with([a, b, c])
        adj = rooms_adjacency(plan)
        assert str(b.id) in adj[str(a.id)]
        assert str(c.id) in adj[str(b.id)]
        assert str(a.id) not in adj[str(c.id)]  # a and c do not touch

    def test_isolated_room_has_empty_set(self):
        a = _rect_room("a", 0, 0, 5, 5)
        b = _rect_room("b", 20, 20, 25, 25)
        plan = _plan_with([a, b])
        adj = rooms_adjacency(plan)
        assert adj[str(a.id)] == set()
        assert adj[str(b.id)] == set()

    def test_corner_touch_is_not_adjacency(self):
        # Meeting at a single point (10,10) — zero-length shared boundary.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 10, 20, 20)
        plan = _plan_with([a, b])
        adj = rooms_adjacency(plan)
        assert adj[str(a.id)] == set()
        assert adj[str(b.id)] == set()


class TestDoorAdjacency:
    def test_door_on_shared_wall_connects_rooms(self):
        # a | b share wall at x=10.  Regenerate walls, place a door on the interior wall.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        plan = _plan_with([a, b])
        walls = regenerate_walls(plan)
        interior = [w for w in walls if not w.exterior][0]
        door = Opening(
            id=uuid4(), kind=OpeningType.door,
            wall_id=interior.id, offset_ft=4.0, width_ft=3.0, height_ft=7.0,
        )
        plan = plan.model_copy(update={"walls": walls, "openings": [door]})
        adj = door_adjacency(plan)
        assert str(b.id) in adj[str(a.id)]
        assert str(a.id) in adj[str(b.id)]

    def test_no_door_means_no_connection(self):
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        plan = _plan_with([a, b])
        walls = regenerate_walls(plan)
        plan = plan.model_copy(update={"walls": walls})
        adj = door_adjacency(plan)
        assert adj[str(a.id)] == set()
        assert adj[str(b.id)] == set()

    def test_reachable_from_follows_door_chain(self):
        # Three rooms a-b-c, door a↔b but not b↔c → c unreachable from a.
        a = _rect_room("a", 0, 0, 10, 10)
        b = _rect_room("b", 10, 0, 20, 10)
        c = _rect_room("c", 20, 0, 30, 10)
        plan = _plan_with([a, b, c])
        walls = regenerate_walls(plan)
        wall_ab = next(
            w for w in walls
            if not w.exterior and set(w.room_ids) == {a.id, b.id}
        )
        door_ab = Opening(
            id=uuid4(), kind=OpeningType.door,
            wall_id=wall_ab.id, offset_ft=4.0, width_ft=3.0, height_ft=7.0,
        )
        plan = plan.model_copy(update={"walls": walls, "openings": [door_ab]})
        reached = reachable_from(str(a.id), door_adjacency(plan))
        assert str(b.id) in reached
        assert str(c.id) not in reached
