"""Default opening placement: doors, windows, ventilators.

Called after `regenerate_walls`, so every door and window is attached to
a real wall by `wall_id`.  Heuristics (not a solver):

  * Entrance door: on the exterior wall nearest y=0 (the road side), on
    a room of type car_porch / lobby / drawing_room / lawn.
  * Interior door: for each room, one door on the longest wall shared
    with a lobby / lounge / dining / passage, centred, avoiding corners.
  * Window: for each habitable room (bedroom, drawing, dining, lounge,
    kitchen, prayer), one window on its longest exterior wall.
  * Ventilator: for each bathroom, one ventilator on its longest
    exterior wall (or a shared wall to an open_courtyard if no
    exterior wall).

Standard sizes come from constants below so they can be tuned without
changing call sites.  Openings that cannot be fitted (too short wall)
are skipped with a log line rather than raising — the loop's rule
engine will catch missing openings as advice findings.
"""
from __future__ import annotations

import logging
from uuid import uuid4

from ..models.plan import (
    Opening,
    OpeningType,
    Plan,
    Room,
    RoomType,
    SwingSide,
    Wall,
)
from .walls import wall_length

logger = logging.getLogger(__name__)


PASSAGE_TYPES = {
    RoomType.lobby, RoomType.tv_lounge, RoomType.dining,
}

HABITABLE_TYPES = {
    RoomType.bedroom, RoomType.master_bedroom,
    RoomType.drawing_room, RoomType.dining, RoomType.tv_lounge,
    RoomType.kitchen, RoomType.prayer_room,
}

OPEN_AIR_TYPES = {RoomType.open_courtyard, RoomType.lawn, RoomType.car_porch}


HUB_TYPES = PASSAGE_TYPES | {RoomType.open_courtyard}
BATH_TYPES = {RoomType.bathroom, RoomType.attached_bath}
# Rooms we never walk *through* to reach another room.
DEAD_END_TYPES = BATH_TYPES | {RoomType.store, RoomType.laundry, RoomType.stair}
# Outdoor rooms that do not need to be reached from inside.
UNREACHED_OK_TYPES = {RoomType.lawn, RoomType.car_porch}
# Pairs that must not share a door.  Mirrors the `rooms_not_door_adjacent`
# advice rules in rules/advice_pk_home.yaml (kept in sync by a unit test).
FORBIDDEN_DOOR_PAIRS = {
    frozenset({RoomType.bedroom, RoomType.kitchen}),
    frozenset({RoomType.master_bedroom, RoomType.kitchen}),
    frozenset({RoomType.kitchen, RoomType.drawing_room}),
}


def _door_forbidden(a: RoomType, b: RoomType) -> bool:
    if frozenset({a, b}) in FORBIDDEN_DOOR_PAIRS:
        return True
    # A bath opens only to a hub or a bedroom, never to the kitchen etc.
    for x, y in ((a, b), (b, a)):
        if x in BATH_TYPES and y not in HUB_TYPES | {
            RoomType.bedroom, RoomType.master_bedroom, RoomType.servant_quarter,
        }:
            return True
    return False


def _pass_through_cost(t: RoomType) -> int:
    if t in HUB_TYPES:
        return 0
    if t in {RoomType.car_porch, RoomType.drawing_room}:
        return 1
    if t in {RoomType.kitchen, RoomType.prayer_room, RoomType.servant_quarter}:
        return 2
    return 3  # bedrooms: last resort


def _repair_connectivity(plan, rooms, entrance_room_id, door_walls, add_door) -> None:
    from collections import defaultdict, deque

    def graph() -> dict[str, set[str]]:
        g: dict[str, set[str]] = defaultdict(set)
        for w in plan.walls:
            if w.id in door_walls and not w.exterior and len(w.room_ids) == 2:
                a, b = str(w.room_ids[0]), str(w.room_ids[1])
                g[a].add(b)
                g[b].add(a)
        return g

    failed: set = set()
    for _ in range(len(rooms) * 2):
        g = graph()
        seen = {entrance_room_id}
        q = deque([entrance_room_id])
        while q:
            r = q.popleft()
            if rooms[r].type in DEAD_END_TYPES and r != entrance_room_id:
                continue
            for n in g.get(r, ()):
                if n not in seen:
                    seen.add(n)
                    q.append(n)
        missing = {
            rid for rid, rm in rooms.items()
            if rid not in seen and rm.type not in UNREACHED_OK_TYPES
        }
        if not missing:
            return
        best: tuple[tuple, Wall] | None = None
        for w in plan.walls:
            if w.exterior or len(w.room_ids) != 2 or w.id in door_walls or w.id in failed:
                continue
            a, b = str(w.room_ids[0]), str(w.room_ids[1])
            for r, u in ((a, b), (b, a)):
                if r not in seen or u not in missing:
                    continue
                rt, ut = rooms[r].type, rooms[u].type
                if rt in DEAD_END_TYPES or _door_forbidden(rt, ut):
                    continue
                key = (_pass_through_cost(rt), -wall_length(w))
                if best is None or key < best[0]:
                    best = (key, w)
        if best is None:
            return
        if not add_door(best[1]):
            failed.add(best[1].id)


DEFAULT_DOOR_WIDTH = 3.0
DEFAULT_DOOR_HEIGHT = 7.0
DEFAULT_ENTRANCE_WIDTH = 3.5
DEFAULT_WINDOW_WIDTH = 4.0
DEFAULT_WINDOW_HEIGHT = 4.0
DEFAULT_WINDOW_SILL = 3.0
DEFAULT_VENT_WIDTH = 1.5
DEFAULT_VENT_HEIGHT = 1.5
DEFAULT_VENT_SILL = 6.0
CORNER_MARGIN = 1.0
MIN_WALL_FOR_OPENING = 3.0


def _rooms_by_id(plan: Plan) -> dict[str, Room]:
    return {str(r.id): r for f in plan.floors for r in f.rooms}


def _walls_for_room(plan: Plan, room_id: str) -> list[Wall]:
    return [w for w in plan.walls if room_id in {str(r) for r in w.room_ids}]


def _other_room(w: Wall, this_id: str) -> str | None:
    for r in w.room_ids:
        if str(r) != this_id:
            return str(r)
    return None


def _place_opening(
    wall: Wall,
    kind: OpeningType,
    width: float,
    height: float,
    sill: float = 0.0,
    swing: SwingSide = SwingSide.none,
    exterior_facing: bool = False,
) -> Opening | None:
    length = wall_length(wall)
    if length < MIN_WALL_FOR_OPENING or length < width + 2 * CORNER_MARGIN:
        logger.debug("wall %s too short for %s (%.2f ft)", wall.id, kind, length)
        return None
    offset = (length - width) / 2.0   # centre
    return Opening(
        id=uuid4(),
        kind=kind,
        wall_id=wall.id,
        offset_ft=offset,
        width_ft=width,
        height_ft=height,
        sill_ft=sill,
        swing=swing,
        exterior_facing=exterior_facing,
    )


def _on_side_boundary(plan: Plan, w: Wall, tol: float = 0.05) -> bool:
    """True if the wall lies on the left or right plot boundary."""
    W = plan.plot.width_ft
    return (abs(w.a.x) < tol and abs(w.b.x) < tol) or (
        abs(w.a.x - W) < tol and abs(w.b.x - W) < tol)


def place_default_openings(plan: Plan) -> list[Opening]:
    """Return a list of Openings for `plan`, using the heuristics above.

    The returned list is intended to replace `plan.openings`; the
    function does not mutate `plan` itself.
    """
    openings: list[Opening] = []
    if not plan.walls:
        logger.warning("place_default_openings: plan has no walls; call "
                       "regenerate_walls first.")
        return openings

    rooms = _rooms_by_id(plan)

    # 1. Entrance door.
    entrance_wall_id = None
    candidates: list[tuple[float, Wall]] = []
    for w in plan.walls:
        if not w.exterior:
            continue
        for rid in (str(x) for x in w.room_ids):
            r = rooms.get(rid)
            if r is None:
                continue
            if r.type in {RoomType.car_porch, RoomType.lobby,
                          RoomType.drawing_room, RoomType.lawn}:
                mid_y = (w.a.y + w.b.y) / 2.0
                candidates.append((mid_y, w))
                break
    if candidates:
        candidates.sort(key=lambda t: (t[0], -wall_length(t[1])))
        ew = candidates[0][1]
        door = _place_opening(
            ew, OpeningType.door, DEFAULT_ENTRANCE_WIDTH, DEFAULT_DOOR_HEIGHT,
            swing=SwingSide.right, exterior_facing=True,
        )
        if door:
            openings.append(door)
            entrance_wall_id = ew.id

    entrance_room_id: str | None = None
    if entrance_wall_id is not None:
        ew = next(w for w in plan.walls if w.id == entrance_wall_id)
        entrance_room_id = str(ew.room_ids[0])

    door_walls: set = set()

    def _add_door(w: Wall) -> bool:
        if w.id in door_walls:
            return True
        door = _place_opening(
            w, OpeningType.door, DEFAULT_DOOR_WIDTH, DEFAULT_DOOR_HEIGHT,
        )
        if door is None:
            return False
        openings.append(door)
        door_walls.add(w.id)
        return True

    # 2a. Attached baths open into the bedroom they are attached to.
    handled: set[str] = set()
    for rid, room in rooms.items():
        if room.type != RoomType.attached_bath or room.attached_to is None:
            continue
        host = str(room.attached_to)
        shared = [w for w in _walls_for_room(plan, rid) if _other_room(w, rid) == host]
        shared.sort(key=wall_length, reverse=True)
        if any(_add_door(w) for w in shared):
            handled.add(rid)

    # 2b. One interior door per room onto a hub (passage or sehan).
    # NOTE (bug fix): earlier versions skipped any room that held the
    # entrance door, so the drawing room never got an inner door and the
    # whole house was cut off from the entrance.
    for rid, room in rooms.items():
        if rid in handled or room.type in OPEN_AIR_TYPES or room.type in PASSAGE_TYPES:
            continue
        pick: tuple[float, Wall] | None = None
        for w in _walls_for_room(plan, rid):
            other = _other_room(w, rid)
            if other is None or other not in rooms:
                continue
            other_room = rooms[other]
            if other_room.type not in HUB_TYPES:
                continue
            if _door_forbidden(room.type, other_room.type):
                continue
            L = wall_length(w)
            if L >= DEFAULT_DOOR_WIDTH + 2 * CORNER_MARGIN and (pick is None or L > pick[0]):
                pick = (L, w)
        if pick is not None:
            _add_door(pick[1])

    # 2c. Connectivity repair: keep adding the cheapest door from the
    # reachable part of the house to an unreachable room until every room
    # can be walked to from the entrance (or no legal door is left).
    if entrance_room_id is not None:
        _repair_connectivity(plan, rooms, entrance_room_id, door_walls, _add_door)

    # 3. Window per habitable room on its longest exterior wall.
    for rid, room in rooms.items():
        if room.type not in HABITABLE_TYPES:
            continue
        # Candidates: exterior walls, then walls onto an open-air room
        # (porch, lawn, sehan).  Side walls on the plot boundary are party
        # walls with the neighbours in a Lahore row of houses, so a window
        # goes there only when nothing else is available.
        cands: list[tuple[tuple, Wall, bool]] = []
        for w in _walls_for_room(plan, rid):
            if w.exterior:
                is_ext = True
            else:
                other = _other_room(w, rid)
                # Roofed car porch does not count as outside air (matches
                # app.checks.common.wall_is_exterior_from).
                if other is None or rooms[other].type not in {
                        RoomType.open_courtyard, RoomType.lawn}:
                    continue
                is_ext = False
            side = _on_side_boundary(plan, w)
            cands.append(((side, -wall_length(w)), w, is_ext))
        cands.sort(key=lambda c: c[0])
        for _, w, is_ext in cands:
            win = _place_opening(
                w, OpeningType.window,
                DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT, sill=DEFAULT_WINDOW_SILL,
                exterior_facing=is_ext,
            )
            if win:
                openings.append(win)
                break

    # 4. Ventilator per bathroom.
    for rid, room in rooms.items():
        if room.type not in {RoomType.bathroom, RoomType.attached_bath}:
            continue
        ext = [w for w in _walls_for_room(plan, rid) if w.exterior]
        vw: Wall | None = None
        if ext:
            ext.sort(key=lambda w: (_on_side_boundary(plan, w), -wall_length(w)))
            vw = ext[0]
            is_ext = True
        else:
            fallback: tuple[float, Wall] | None = None
            for w in _walls_for_room(plan, rid):
                other = _other_room(w, rid)
                if other and rooms[other].type in OPEN_AIR_TYPES:
                    L = wall_length(w)
                    if fallback is None or L > fallback[0]:
                        fallback = (L, w)
            if fallback:
                vw = fallback[1]
                is_ext = False
        if vw is None:
            continue
        vent = _place_opening(
            vw, OpeningType.ventilator,
            DEFAULT_VENT_WIDTH, DEFAULT_VENT_HEIGHT, sill=DEFAULT_VENT_SILL,
            exterior_facing=is_ext,
        )
        if vent:
            openings.append(vent)

    return openings
