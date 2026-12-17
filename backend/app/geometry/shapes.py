"""Room-level geometry primitives used by rule checks and the wall regenerator.

Everything here is pure: takes Pydantic objects, returns numbers or Shapely
geometries.  No Pydantic mutation, no I/O.
"""
from __future__ import annotations

from collections.abc import Iterable

from shapely.geometry import Polygon as ShPoly
from shapely.geometry import box
from shapely.ops import unary_union

from ..config import settings
from ..models.plan import Plan, Plot, Point, Room
from .validate import to_shapely


def room_polygon(room: Room) -> ShPoly:
    return to_shapely(room.polygon)


def room_area(room: Room) -> float:
    return room_polygon(room).area


def room_centroid(room: Room) -> Point:
    c = room_polygon(room).centroid
    return Point(x=float(c.x), y=float(c.y))


def room_width(room: Room) -> float:
    """Shortest side of the minimum rotated bounding rectangle.

    For a rectangular room this is its narrower dimension; for an L-shape
    it is the width of the thickest leg of the enclosing rotated rectangle,
    which is a reasonable proxy for "clear width" when checking bylaws.
    """
    sp = room_polygon(room)
    mrr = sp.minimum_rotated_rectangle
    if mrr.is_empty or mrr.geom_type != "Polygon":
        return 0.0
    coords = list(mrr.exterior.coords)[:-1]
    sides: list[float] = []
    for i in range(len(coords)):
        ax, ay = coords[i]
        bx, by = coords[(i + 1) % len(coords)]
        sides.append(((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5)
    return min(sides) if sides else 0.0


def rooms_overlap(a: Room, b: Room, tol: float | None = None) -> float:
    """Return the overlapping area in sq ft, 0 if the rooms only touch."""
    if tol is None:
        tol = settings.overlap_tolerance_ft
    pa = room_polygon(a)
    pb = room_polygon(b)
    inter = pa.intersection(pb)
    if inter.is_empty:
        return 0.0
    area = float(inter.area)
    return 0.0 if area < tol else area


def shared_edge_length(a: Room, b: Room, tol: float | None = None) -> float:
    """Length of the common boundary of two rooms (feet).

    0 if they don't touch, > 0 if they share a wall segment.  Rooms that
    merely touch at a corner give a tiny length < tol which is reported as 0.
    """
    if tol is None:
        tol = settings.snap_tolerance_ft
    pa = room_polygon(a).boundary
    pb = room_polygon(b).boundary
    inter = pa.intersection(pb)
    if inter.is_empty:
        return 0.0
    length = float(getattr(inter, "length", 0.0) or 0.0)
    return 0.0 if length < tol else length


def plot_polygon(plot: Plot) -> ShPoly:
    """Plot rectangle at origin (0, 0) to (width_ft, depth_ft).

    Coordinate system: +x to the right along the road, +y into the plot
    (away from the road).  See /docs/01_data_model.md §3.
    """
    return box(0.0, 0.0, plot.width_ft, plot.depth_ft)


def buildable_area(
    plot: Plot,
    front_setback: float = 0.0,
    rear_setback: float = 0.0,
    left_setback: float = 0.0,
    right_setback: float = 0.0,
) -> ShPoly:
    """Return the plot rectangle shrunk by the given setbacks.

    Front is the road side (y = 0); rear is the far side (y = depth_ft).
    Setback values are taken as parameters, never hard-coded, so the same
    function serves both LDA 5-marla and any future authority.
    """
    x1 = left_setback
    x2 = plot.width_ft - right_setback
    y1 = front_setback
    y2 = plot.depth_ft - rear_setback
    if x2 <= x1 or y2 <= y1:
        return box(0, 0, 0, 0)
    return box(x1, y1, x2, y2)


def is_room_inside_plot(room: Room, plot: Plot, tol: float | None = None) -> bool:
    """True iff the room polygon is inside (or exactly on the boundary of) the plot."""
    if tol is None:
        tol = settings.overlap_tolerance_ft
    diff = room_polygon(room).difference(plot_polygon(plot))
    return float(diff.area) < tol


def covered_area(
    plan: Plan,
    floor_index: int = 0,
    excluded_types: Iterable[str] = ("lawn", "open_courtyard", "car_porch"),
) -> float:
    """Sum of room areas that count as covered construction on a floor.

    Lawn, open courtyard (sehan) and open car porch are excluded by default.
    The actual LDA treatment (especially car porch) is still TBD — see
    /docs/04_risks_and_questions.md.  Pass excluded_types=() to include them.
    """
    floor = next((f for f in plan.floors if f.index == floor_index), None)
    if floor is None:
        return 0.0
    excluded = set(excluded_types)
    polys = [room_polygon(r) for r in floor.rooms if r.type.value not in excluded]
    if not polys:
        return 0.0
    return float(unary_union(polys).area)
