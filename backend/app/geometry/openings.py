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

    # 2. One interior door per non-passage, non-open-air room onto a passage.
    for rid, room in rooms.items():
        if room.type in OPEN_AIR_TYPES or room.type in PASSAGE_TYPES:
            continue
        pick: tuple[float, Wall] | None = None
        skip = False
        for w in _walls_for_room(plan, rid):
            if entrance_wall_id is not None and w.id == entrance_wall_id:
                skip = True
                break
            other = _other_room(w, rid)
            if other is None:
                continue
            other_room = rooms.get(other)
            if other_room and other_room.type in PASSAGE_TYPES:
                L = wall_length(w)
                if pick is None or L > pick[0]:
                    pick = (L, w)
        if skip or pick is None:
            continue
        door = _place_opening(
            pick[1], OpeningType.door, DEFAULT_DOOR_WIDTH, DEFAULT_DOOR_HEIGHT,
        )
        if door:
            openings.append(door)

    # 3. Window per habitable room on its longest exterior wall.
    for rid, room in rooms.items():
        if room.type not in HABITABLE_TYPES:
            continue
        ext_walls = [w for w in _walls_for_room(plan, rid) if w.exterior]
        if not ext_walls:
            continue
        ext_walls.sort(key=wall_length, reverse=True)
        win = _place_opening(
            ext_walls[0], OpeningType.window,
            DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT, sill=DEFAULT_WINDOW_SILL,
            exterior_facing=True,
        )
        if win:
            openings.append(win)

    # 4. Ventilator per bathroom.
    for rid, room in rooms.items():
        if room.type not in {RoomType.bathroom, RoomType.attached_bath}:
            continue
        ext = [w for w in _walls_for_room(plan, rid) if w.exterior]
        vw: Wall | None = None
        if ext:
            ext.sort(key=wall_length, reverse=True)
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
