# 01 — Data Model

All lengths are **decimal feet** (e.g. `11.5` = 11'-6"). Conversion to/from ft-in and sq-ft/marla happens only in `backend/units.py` and in `frontend/src/units.ts` (both wrap the same rules).

## 1. Pydantic schema (Plan JSON)

```python
# backend/models/plan.py  (Pydantic v2)
from __future__ import annotations
from enum import Enum
from typing import Literal, Optional
from pydantic import BaseModel, Field, ConfigDict
from uuid import UUID

# ---- Enums ----

class Facing(str, Enum):
    N = "N"; NE = "NE"; E = "E"; SE = "SE"
    S = "S"; SW = "SW"; W = "W"; NW = "NW"

class RoomType(str, Enum):
    bedroom          = "bedroom"
    master_bedroom   = "master_bedroom"
    bathroom         = "bathroom"
    attached_bath    = "attached_bath"    # bath reachable only from one bedroom
    kitchen          = "kitchen"
    drawing_room     = "drawing_room"
    dining           = "dining"
    tv_lounge        = "tv_lounge"
    car_porch        = "car_porch"
    lawn             = "lawn"
    store            = "store"
    servant_quarter  = "servant_quarter"
    stair            = "stair"
    lobby            = "lobby"            # a.k.a. passage / corridor
    laundry          = "laundry"
    open_courtyard   = "open_courtyard"   # sehan
    prayer_room      = "prayer_room"
    other            = "other"

class OpeningType(str, Enum):
    door       = "door"
    window     = "window"
    ventilator = "ventilator"             # small high-sill opening
    opening    = "opening"                # door-less threshold

class SwingSide(str, Enum):
    left   = "left"
    right  = "right"
    double = "double"
    sliding = "sliding"
    none   = "none"

class RoadSide(str, Enum):
    front = "front"; rear = "rear"; left = "left"; right = "right"

# ---- Geometry primitives ----

class Point(BaseModel):
    x: float                              # feet, +x = towards right side of plot
    y: float                              # feet, +y = towards front (road)

class Polygon(BaseModel):
    """Closed, simple polygon, counter-clockwise, no self-intersections."""
    outer: list[Point] = Field(min_length=3)
    holes: list[list[Point]] = Field(default_factory=list)

# ---- Plot / floor ----

class Plot(BaseModel):
    width_ft: float                       # along x (perpendicular to road)
    depth_ft: float                       # along y (into the plot from the road)
    facing: Facing                        # direction of the FRONT road side
    road_sides: list[RoadSide] = Field(default_factory=lambda: [RoadSide.front])
    society: Optional[str] = None         # e.g. "DHA Phase 5" — optional free text
    authority: Literal["LDA"] = "LDA"     # MVP is LDA only; kept for future

class Floor(BaseModel):
    index: int                            # 0 = ground, 1 = first, ...
    height_ft: float = 10.0               # floor-to-floor
    rooms: list["Room"]
    stairs: list["Stair"] = Field(default_factory=list)

# ---- Rooms / walls / openings ----

class Room(BaseModel):
    id: UUID
    type: RoomType
    name: str                             # user-facing, e.g. "Master Bedroom"
    polygon: Polygon                      # in floor-local coords, feet
    attached_to: Optional[UUID] = None    # for attached_bath, points to its bedroom
    notes: Optional[str] = None
    model_config = ConfigDict(extra="forbid")

class Wall(BaseModel):
    """Derived from room edges. The planner does not author walls directly."""
    id: UUID
    a: Point
    b: Point
    thickness_ft: float = 0.75            # 9 inch default
    exterior: bool                        # True if on plot boundary
    room_ids: list[UUID]                  # 1 if exterior, 2 if shared interior
    bearing: bool = False                 # advisory; MVP does not use

class Opening(BaseModel):
    id: UUID
    kind: OpeningType
    wall_id: UUID
    offset_ft: float                      # distance from wall.a along the wall
    width_ft: float
    height_ft: float
    sill_ft: float = 0.0                  # 0 for doors; ~3 ft for windows
    swing: SwingSide = SwingSide.none
    exterior_facing: bool = False         # cached from its wall
    model_config = ConfigDict(extra="forbid")

class Stair(BaseModel):
    id: UUID
    polygon: Polygon
    direction: Literal["up", "down"] = "up"
    tread_ft: float = 0.833               # 10"
    riser_ft: float = 0.583               # 7"
    width_ft: float = 3.0
    connects_floors: tuple[int, int]      # (from, to)

# ---- Furniture (reserved for later, but modelled now) ----

class Furniture(BaseModel):
    id: UUID
    room_id: UUID
    kind: str                             # free string in MVP: "bed_queen", "sofa_3"
    polygon: Polygon
    rotation_deg: float = 0.0

# ---- Meta / top-level ----

class Brief(BaseModel):
    raw_text: Optional[str] = None
    bedrooms: int = 3
    bathrooms: int = 3
    needs_drawing_room: bool = True
    needs_tv_lounge: bool = True
    needs_car_porch: bool = True
    needs_servant_quarter: bool = False
    floors: int = 1
    extras: dict[str, str | int | bool] = Field(default_factory=dict)

class Meta(BaseModel):
    plan_id: UUID
    version: int                          # increments on every mutation
    created_by: Literal["llm", "user", "library"] = "llm"
    created_at: str                       # ISO-8601
    brief: Brief
    note: str = "Pre-design aid — not an approved drawing."

class Plan(BaseModel):
    meta: Meta
    plot: Plot
    floors: list[Floor]
    # Walls and openings are stored per floor but kept at Plan level for easy indexing
    walls: list[Wall] = Field(default_factory=list)
    openings: list[Opening] = Field(default_factory=list)
    furniture: list[Furniture] = Field(default_factory=list)
    model_config = ConfigDict(extra="forbid")
```

Pydantic `extra="forbid"` is deliberate: the LLM gets exactly one schema and may not sneak fields in.

## 2. How rooms, walls and openings stay in sync

**Your suggestion is right — with two small changes.**

### Chosen model: rooms are the source of truth

- The planner (LLM or user) authors **only rooms** (polygons) and **opening intents** attached to rooms (e.g. "this bedroom has a door onto lobby, 3'-0" wide, roughly in the middle").
- `backend/geometry/walls.py` runs on every mutation and **regenerates `walls`** from room edges. Algorithm:
  1. For each room, walk its polygon edges counter-clockwise.
  2. Merge collinear overlapping edges from two rooms into one **interior shared wall** (`room_ids: [a, b]`).
  3. Edges on the plot boundary become **exterior walls** (`exterior=True`, `room_ids:[a]`).
  4. Stable wall IDs are derived from a hash of the sorted room-id pair + a canonicalised segment, so a wall keeps its ID across small edits.
- **Openings keep their relative position** on their wall by storing `offset_ft` as a fraction? **No — store it in feet, but recompute on wall edit** (see "edge cases" below). Fractions are tempting but bite us when thicknesses change.

### Two refinements to your suggestion

1. **Openings attach to a wall by `(room_ids_set, segment_hash)`, not raw UUID.** The wall UUID is just a cache. If walls regenerate, openings look up their new wall by the logical key and update `wall_id`. If no matching wall exists any more (the room moved away from its neighbour), the opening is **not deleted**; it is marked `orphaned=True` in a transient layer the UI shows as a red dot. The user chooses whether to keep, delete, or re-attach. **The LLM is not allowed to resolve orphans silently.**
2. **Wall thickness is a property of the wall, not the room.** Default 0.75 ft (9 in) exterior, 0.375 ft (4.5 in) interior-non-bearing. The regenerator sets thickness from a small lookup; users can override per-wall in the inspector. Room polygons are **centreline** polygons. The checker uses the centreline for topology and the thickened polygon for setback measurement.

### Edge cases

- **Two rooms share a wall and the user moves one by 2 inches**: shared edge becomes two very short collinear segments. The regenerator snaps co-linear edges within a `SNAP_FT = 0.0417` (half an inch) tolerance back into one shared wall. Below that, they split into two parallel exterior-of-each walls with a tiny slot — the checker flags "slot between rooms" as an error.
- **Opening wider than its wall after a resize**: the opening is clamped to `min(width_ft, wall_length - 2 * end_margin)` and flagged `clamped=True` so the UI can show "Window was 5'-0", reduced to 4'-2" to fit".
- **Door across a corner**: not allowed; if a door's span crosses a wall endpoint, it is rejected by the schema-level validator.
- **Non-manifold geometry (three rooms meet at a line segment)**: a shared edge may belong to two rooms only. The regenerator splits into separate segments at every vertex of any abutting room's polygon before matching.
- **Interior "courtyard" (sehan)**: modelled as a room of type `open_courtyard` with no roof; walls facing it are still exterior for light/ventilation purposes. The checker has a flag `treat_as_exterior_for_light: true` on this room type.
- **Stairs**: own polygon; no walls auto-generated around them unless you draw a room around them. A stair's polygon must lie inside one room (usually `stair` or `lobby`).

## 3. Coordinate system

- **Origin: front-left corner of the plot, as seen from the road.** Looking from the road at the plot:
  - `+x` goes **right** along the plot front.
  - `+y` goes **into** the plot (away from the road).
- **Why front-left, not rear-left**: setbacks are the first checks, and the **front setback** is the one users think about most ("how far is the house from the road?"). Keeping the road at `y=0` makes `front_setback = min_room_y` — a one-liner in Shapely and obvious to a reader. It also matches how LDA drawings are usually dimensioned ("from road boundary").
- **`plot.facing`** records which **compass direction** the `+y` axis points away from. A south-facing plot has `facing = "S"` and the house sits north of the road, so `+y` points north. The checker never uses the compass; it uses the local frame. The 3D view and the natural-light rule use `facing` to orient the sun.
- **Floor-local**: each `Floor`'s rooms are in the same coordinate frame as the plot. No per-floor translation.
- **Units everywhere in the model**: feet. The frontend converts to pixels with a single `ftToPx(ft, scale)` and back.
