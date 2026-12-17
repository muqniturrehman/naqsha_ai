"""Pydantic v2 schema for a NaqshaAI floor plan.

Mirrors /docs/01_data_model.md.  All lengths are decimal feet; conversion
to/from ft-in, sq-ft and marla happens only in app.geometry.units.
"""
from __future__ import annotations

from datetime import UTC, datetime
from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

# ---------- Enums ----------

class Facing(str, Enum):
    N = "N"
    NE = "NE"
    E = "E"
    SE = "SE"
    S = "S"
    SW = "SW"
    W = "W"
    NW = "NW"


class RoomType(str, Enum):
    bedroom = "bedroom"
    master_bedroom = "master_bedroom"
    bathroom = "bathroom"
    attached_bath = "attached_bath"
    kitchen = "kitchen"
    drawing_room = "drawing_room"
    dining = "dining"
    tv_lounge = "tv_lounge"
    car_porch = "car_porch"
    lawn = "lawn"
    store = "store"
    servant_quarter = "servant_quarter"
    stair = "stair"
    lobby = "lobby"
    laundry = "laundry"
    open_courtyard = "open_courtyard"
    prayer_room = "prayer_room"
    other = "other"


class OpeningType(str, Enum):
    door = "door"
    window = "window"
    ventilator = "ventilator"
    opening = "opening"


class SwingSide(str, Enum):
    left = "left"
    right = "right"
    double = "double"
    sliding = "sliding"
    none = "none"


class RoadSide(str, Enum):
    front = "front"
    rear = "rear"
    left = "left"
    right = "right"


# ---------- Geometry primitives ----------

class Point(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: float
    y: float


class Polygon(BaseModel):
    """Closed, simple polygon. `outer` is the outer ring (last point != first).
    Shapely closes it automatically when converting.  CCW orientation is expected
    but not enforced here — app.geometry.validate reports non-simple polygons.
    """
    model_config = ConfigDict(extra="forbid")
    outer: list[Point] = Field(min_length=3)
    holes: list[list[Point]] = Field(default_factory=list)


# ---------- Plot / floor ----------

class Plot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    width_ft: float = Field(gt=0)
    depth_ft: float = Field(gt=0)
    facing: Facing
    road_sides: list[RoadSide] = Field(default_factory=lambda: [RoadSide.front])
    society: str | None = None
    authority: Literal["LDA"] = "LDA"


# ---------- Rooms / walls / openings ----------

class Room(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    type: RoomType
    name: str
    polygon: Polygon
    attached_to: UUID | None = None  # for attached_bath → bedroom, etc.
    notes: str | None = None


class Wall(BaseModel):
    """Derived from room edges by app.geometry.walls.regenerate_walls.
    Not authored by users or the LLM directly.
    """
    model_config = ConfigDict(extra="forbid")
    id: UUID
    a: Point
    b: Point
    thickness_ft: float = 0.75
    exterior: bool            # True iff only one room uses this wall
    room_ids: list[UUID]      # len 1 if exterior, 2 if shared interior
    bearing: bool = False


class Opening(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    kind: OpeningType
    wall_id: UUID
    offset_ft: float = Field(ge=0)
    width_ft: float = Field(gt=0)
    height_ft: float = Field(gt=0)
    sill_ft: float = 0.0
    swing: SwingSide = SwingSide.none
    exterior_facing: bool = False


class Stair(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    polygon: Polygon
    direction: Literal["up", "down"] = "up"
    tread_ft: float = 0.833   # 10"
    riser_ft: float = 0.583   # 7"
    width_ft: float = 3.0
    connects_floors: tuple[int, int]


class Furniture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    room_id: UUID
    kind: str
    polygon: Polygon
    rotation_deg: float = 0.0


class Floor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    index: int = Field(ge=0)
    height_ft: float = 10.0
    rooms: list[Room] = Field(default_factory=list)
    stairs: list[Stair] = Field(default_factory=list)


# ---------- Brief / meta ----------

class Brief(BaseModel):
    model_config = ConfigDict(extra="forbid")
    raw_text: str | None = None
    bedrooms: int = 3
    bathrooms: int = 3
    attached_baths: int = 1
    needs_drawing_room: bool = True
    needs_tv_lounge: bool = True
    needs_dining: bool = True
    needs_car_porch: bool = True
    needs_servant_quarter: bool = False
    needs_store: bool = True
    needs_lawn: bool = False
    needs_sehan: bool = False
    needs_prayer_room: bool = False
    kitchen_type: Literal["open", "closed"] = "closed"
    special_notes: str | None = None
    floors: int = 1
    extras: dict[str, str | int | bool] = Field(default_factory=dict)


class Meta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_id: UUID
    version: int = 1
    created_by: Literal["llm", "user", "library"] = "llm"
    created_at: str = Field(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )
    brief: Brief = Field(default_factory=Brief)
    note: str = "Pre-design aid — not an approved drawing."


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    meta: Meta
    plot: Plot
    floors: list[Floor]
    walls: list[Wall] = Field(default_factory=list)
    openings: list[Opening] = Field(default_factory=list)
    furniture: list[Furniture] = Field(default_factory=list)
