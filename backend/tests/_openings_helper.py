"""Test-only helpers to construct openings (doors, windows, ventilators)
on a Plan whose walls have been regenerated.

Keeps the sample JSON files pure-geometry.  A test that wants to exercise
openings-dependent checks calls `add_standard_openings(plan)` to get back
a plan with a realistic set of doors on interior walls and windows /
ventilators on exterior walls.
"""
from __future__ import annotations

from uuid import uuid4

from app.geometry.walls import regenerate_walls, wall_length
from app.models.plan import (
    Opening,
    OpeningType,
    Plan,
    Room,
    SwingSide,
    Wall,
)

_TOL = 1e-3


# ---------- Low-level helpers ----------

def _room_by_name(plan: Plan, name: str) -> Room:
    for f in plan.floors:
        for r in f.rooms:
            if r.name == name:
                return r
    raise KeyError(f"room not found: {name!r}")


def _ensure_walls(plan: Plan) -> Plan:
    if plan.walls:
        return plan
    return plan.model_copy(update={"walls": regenerate_walls(plan)})


def _wall_on_side(
    plan: Plan, room: Room, side: str, prefer_exterior: bool
) -> Wall:
    """Find one of `room`'s walls that lies on the named side of its bounding box.

    side: 'N' | 'S' | 'E' | 'W' (room-local, y-up).
    When several walls match, the one matching `prefer_exterior` wins; among
    those, the longest.
    """
    from app.geometry.shapes import room_polygon
    minx, miny, maxx, maxy = room_polygon(room).bounds
    candidates: list[Wall] = []
    for w in plan.walls:
        if room.id not in w.room_ids:
            continue
        on_side = False
        if side == "S":
            on_side = abs(w.a.y - miny) < _TOL and abs(w.b.y - miny) < _TOL
        elif side == "N":
            on_side = abs(w.a.y - maxy) < _TOL and abs(w.b.y - maxy) < _TOL
        elif side == "W":
            on_side = abs(w.a.x - minx) < _TOL and abs(w.b.x - minx) < _TOL
        elif side == "E":
            on_side = abs(w.a.x - maxx) < _TOL and abs(w.b.x - maxx) < _TOL
        else:
            raise ValueError(f"unknown side: {side!r}")
        if on_side:
            candidates.append(w)
    if not candidates:
        raise ValueError(
            f"no wall on {side} side of {room.name!r} "
            f"(room bounds: x={minx}..{maxx}, y={miny}..{maxy})"
        )
    candidates.sort(
        key=lambda w: (w.exterior != prefer_exterior, -wall_length(w))
    )
    return candidates[0]


def _wall_between(plan: Plan, a: Room, b: Room) -> Wall:
    for w in plan.walls:
        if not w.exterior and set(w.room_ids) == {a.id, b.id}:
            return w
    raise ValueError(f"no shared interior wall between {a.name!r} and {b.name!r}")


def _append(plan: Plan, op: Opening) -> Plan:
    return plan.model_copy(update={"openings": list(plan.openings) + [op]})


# ---------- Public builders ----------

def add_exterior_opening(
    plan: Plan,
    room_name: str,
    side: str,
    kind: OpeningType,
    *,
    width_ft: float = 3.5,
    height_ft: float = 4.5,
    sill_ft: float = 3.0,
) -> Plan:
    """Place a window / ventilator / exterior door on the named side."""
    plan = _ensure_walls(plan)
    room = _room_by_name(plan, room_name)
    wall = _wall_on_side(plan, room, side, prefer_exterior=True)
    L = wall_length(wall)
    w = min(width_ft, max(1.0, L - 1.0))
    off = (L - w) / 2.0
    op = Opening(
        id=uuid4(),
        kind=kind,
        wall_id=wall.id,
        offset_ft=off,
        width_ft=w,
        height_ft=height_ft,
        sill_ft=sill_ft,
        exterior_facing=wall.exterior,
    )
    return _append(plan, op)


def add_entrance_door(
    plan: Plan, room_name: str, side: str = "S", width_ft: float = 3.5
) -> Plan:
    """A main-entrance door sits on an exterior wall of the named room."""
    return add_exterior_opening(
        plan, room_name, side, OpeningType.door,
        width_ft=width_ft, height_ft=7.0, sill_ft=0.0,
    )


def add_interior_door(
    plan: Plan, room_a_name: str, room_b_name: str, width_ft: float = 3.0
) -> Plan:
    plan = _ensure_walls(plan)
    a = _room_by_name(plan, room_a_name)
    b = _room_by_name(plan, room_b_name)
    wall = _wall_between(plan, a, b)
    L = wall_length(wall)
    w = min(width_ft, max(2.0, L - 1.0))
    off = (L - w) / 2.0
    op = Opening(
        id=uuid4(),
        kind=OpeningType.door,
        wall_id=wall.id,
        offset_ft=off,
        width_ft=w,
        height_ft=7.0,
        sill_ft=0.0,
        swing=SwingSide.right,
    )
    return _append(plan, op)


# ---------- The full "make sample_01 habitable" fixture ----------

def add_standard_openings_sample_01(plan: Plan) -> Plan:
    """Add the complete door + window set the sample_01 layout expects.

    Layout (from plan_library/sample_01_clean.json):

        Row 1 (y=0..12):   Car Porch   | Drawing Room
        Row 2 (y=12..22):  Lobby | Dining | Kitchen
        Row 3 (y=22..28):  Common Bath | Store | TV Lounge
        Row 4 (y=28..40):  Bedroom 1 | Master Bedroom
        Row 5 (y=37..45):  Bedroom 2
        Row 6 (y=40..45):                Master Bath
    """
    plan = _ensure_walls(plan)

    # Main entrance: drawing room on the road side.
    plan = add_entrance_door(plan, "Drawing Room", side="S")

    # Circulation doors — a spanning tree from drawing room to every
    # indoor room.  (Car porch is excluded from the circulation check.)
    for a, b in (
        ("Drawing Room", "Dining"),
        ("Dining", "Lobby"),
        ("Dining", "Kitchen"),
        ("Dining", "Store"),
        ("Lobby", "Common Bath"),
        ("Store", "TV Lounge"),
        ("TV Lounge", "Master Bedroom"),
        ("Store", "Bedroom 1"),
        ("Bedroom 1", "Bedroom 2"),
        ("Master Bedroom", "Master Bath"),
    ):
        plan = add_interior_door(plan, a, b)

    # Exterior windows on every habitable room + bath ventilators.
    for room_name, side, kind in (
        ("Drawing Room",   "S", OpeningType.window),
        ("Kitchen",        "E", OpeningType.window),
        ("TV Lounge",      "E", OpeningType.window),
        ("Bedroom 1",      "W", OpeningType.window),
        ("Master Bedroom", "E", OpeningType.window),
        ("Bedroom 2",      "W", OpeningType.window),
        ("Common Bath",    "W", OpeningType.ventilator),
        ("Master Bath",    "E", OpeningType.ventilator),
    ):
        plan = add_exterior_opening(plan, room_name, side, kind)

    return plan


def add_standard_openings_sample_02(plan: Plan) -> Plan:
    """Realistic door + window set for the sample_02 layout (with sehan).

    Rooms (east-facing plot): Car Porch | Drawing Room /
    Lobby | Sehan (open_courtyard) | Kitchen /
    Dining | Master Bath (attached) /
    Bedroom 1 | Master Bedroom /
    Common Bath | Bedroom 2 | TV Lounge.

    This fixture makes sample_02 habitable; it does NOT paper over the
    known design issues (kitchen shares a wall with the attached bath,
    bedroom 2 is only 7 ft wide), so those checks still fail.
    """
    plan = _ensure_walls(plan)

    plan = add_entrance_door(plan, "Drawing Room", side="S")

    for a, b in (
        ("Drawing Room", "Lobby"),
        ("Lobby", "Dining"),
        ("Dining", "Master Bath"),
        ("Lobby", "Bedroom 1"),
        ("Bedroom 1", "Master Bedroom"),
        ("Bedroom 1", "Common Bath"),
        ("Bedroom 1", "Bedroom 2"),
        ("Master Bedroom", "TV Lounge"),
        ("Master Bedroom", "Master Bath"),
    ):
        # Some of these pairs may not share a wall in the layout; skip those.
        try:
            plan = add_interior_door(plan, a, b)
        except ValueError:
            pass

    # Kitchen opens onto the sehan (open courtyard) so it still counts as
    # ventilated to outside air.
    try:
        plan = add_interior_door(plan, "Kitchen", "Sehan")
    except ValueError:
        pass
    try:
        plan = add_interior_door(plan, "Dining", "Sehan")
    except ValueError:
        pass

    for room_name, side, kind in (
        ("Drawing Room",   "S", OpeningType.window),
        ("Kitchen",        "E", OpeningType.window),
        ("TV Lounge",      "E", OpeningType.window),
        ("Bedroom 1",      "W", OpeningType.window),
        ("Master Bedroom", "E", OpeningType.window),
        ("Bedroom 2",      "N", OpeningType.window),
        ("Common Bath",    "W", OpeningType.ventilator),
        ("Master Bath",    "E", OpeningType.ventilator),
    ):
        try:
            plan = add_exterior_opening(plan, room_name, side, kind)
        except ValueError:
            pass

    return plan
