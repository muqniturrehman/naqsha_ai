"""Regenerate walls from room polygons.

Rooms are the source of truth for layout.  This module walks every room's
edges, finds collinear overlaps with other rooms' edges, and emits:

* one interior wall per shared segment (room_ids has 2 entries), and
* one exterior wall per non-shared segment of each edge (room_ids has 1 entry).

Wall UUIDs are stable across regenerations: they are a UUIDv5 derived from the
sorted room-id set plus the segment endpoints, so an unchanged wall keeps its
id even when the plan version changes.
"""
from __future__ import annotations

from collections.abc import Iterable
from uuid import NAMESPACE_URL, UUID, uuid5

from shapely.geometry import LineString

from ..config import settings
from ..models.plan import Plan, Point, Room, Wall

# ---------- Helpers ----------

def _edges_of_room(room: Room) -> list[tuple[Point, Point]]:
    pts = room.polygon.outer
    return [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]


def _segment_key(a: Point, b: Point) -> str:
    pts = sorted([(round(a.x, 4), round(a.y, 4)), (round(b.x, 4), round(b.y, 4))])
    return f"{pts[0][0]},{pts[0][1]};{pts[1][0]},{pts[1][1]}"


def _stable_wall_uuid(room_ids: Iterable[UUID], a: Point, b: Point) -> UUID:
    ids_sorted = "+".join(sorted(str(r) for r in room_ids))
    seg = _segment_key(a, b)
    return uuid5(NAMESPACE_URL, f"naqsha-wall|{ids_sorted}|{seg}")


def _are_collinear(e1: LineString, e2: LineString, tol: float) -> bool:
    """Both endpoints of e2 lie within `tol` of the infinite line through e1."""
    c1 = list(e1.coords)
    c2 = list(e2.coords)
    (x1, y1), (x2, y2) = c1[0], c1[-1]
    dx, dy = x2 - x1, y2 - y1
    L = (dx * dx + dy * dy) ** 0.5
    if L < 1e-9:
        return False
    for (x, y) in [c2[0], c2[-1]]:
        d = abs((-dy) * (x - x1) + dx * (y - y1)) / L
        if d > tol:
            return False
    return True


def _overlap_on_edge(
    edge: LineString, other: LineString, tol: float
) -> tuple[float, float] | None:
    """If `other` is collinear with `edge` and overlaps it, return the (lo, hi)
    parameter range along `edge` (in feet from edge.coords[0]).  Else None.
    """
    if not _are_collinear(edge, other, tol):
        return None
    edge_len = edge.length
    from shapely.geometry import Point as ShPoint
    c = list(other.coords)
    ta = edge.project(ShPoint(c[0]))
    tb = edge.project(ShPoint(c[-1]))
    lo = max(0.0, min(ta, tb))
    hi = min(edge_len, max(ta, tb))
    if hi - lo <= tol:
        return None
    return lo, hi


def _merge_ranges(
    ranges: list[tuple[float, float]], tol: float
) -> list[tuple[float, float]]:
    if not ranges:
        return []
    ranges = sorted(ranges)
    merged = [ranges[0]]
    for lo, hi in ranges[1:]:
        if lo <= merged[-1][1] + tol:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


# ---------- Public API ----------

def regenerate_walls(
    plan: Plan,
    exterior_thickness: float | None = None,
    interior_thickness: float | None = None,
    snap_tol: float | None = None,
) -> list[Wall]:
    """Build the wall list from `plan.floors[*].rooms`.

    All thicknesses default to the values in `app.config.settings`.  The
    returned list contains walls for every floor, in no guaranteed order.
    """
    if exterior_thickness is None:
        exterior_thickness = settings.exterior_wall_thickness_ft
    if interior_thickness is None:
        interior_thickness = settings.interior_wall_thickness_ft
    if snap_tol is None:
        snap_tol = settings.snap_tolerance_ft

    walls: list[Wall] = []
    for floor in plan.floors:
        rooms = floor.rooms
        # Precompute Shapely LineStrings for each room's edges.
        room_edges: dict[UUID, list[LineString]] = {}
        for r in rooms:
            edges: list[LineString] = []
            for a, b in _edges_of_room(r):
                ls = LineString([(a.x, a.y), (b.x, b.y)])
                if ls.length > snap_tol:
                    edges.append(ls)
            room_edges[r.id] = edges

        # For each room, scan each edge for overlaps with every other room's edges.
        for r in rooms:
            for edge in room_edges[r.id]:
                overlaps: list[tuple[UUID, tuple[float, float]]] = []
                for other in rooms:
                    if other.id == r.id:
                        continue
                    for oe in room_edges[other.id]:
                        rng = _overlap_on_edge(edge, oe, snap_tol)
                        if rng is not None:
                            overlaps.append((other.id, rng))

                # Interior wall per overlap, but only emit once per pair.
                for other_rid, (lo, hi) in overlaps:
                    if str(r.id) >= str(other_rid):
                        continue
                    pa_sp = edge.interpolate(lo)
                    pb_sp = edge.interpolate(hi)
                    a_pt = Point(x=float(pa_sp.x), y=float(pa_sp.y))
                    b_pt = Point(x=float(pb_sp.x), y=float(pb_sp.y))
                    walls.append(
                        Wall(
                            id=_stable_wall_uuid([r.id, other_rid], a_pt, b_pt),
                            a=a_pt,
                            b=b_pt,
                            thickness_ft=interior_thickness,
                            exterior=False,
                            room_ids=[r.id, other_rid],
                        )
                    )

                # Exterior parts = edge minus merged overlap ranges.
                merged = _merge_ranges([rng for _, rng in overlaps], snap_tol)
                cursor = 0.0
                edge_len = edge.length
                exterior_ranges: list[tuple[float, float]] = []
                for lo, hi in merged:
                    if lo - cursor > snap_tol:
                        exterior_ranges.append((cursor, lo))
                    cursor = max(cursor, hi)
                if edge_len - cursor > snap_tol:
                    exterior_ranges.append((cursor, edge_len))

                for lo, hi in exterior_ranges:
                    pa_sp = edge.interpolate(lo)
                    pb_sp = edge.interpolate(hi)
                    a_pt = Point(x=float(pa_sp.x), y=float(pa_sp.y))
                    b_pt = Point(x=float(pb_sp.x), y=float(pb_sp.y))
                    walls.append(
                        Wall(
                            id=_stable_wall_uuid([r.id], a_pt, b_pt),
                            a=a_pt,
                            b=b_pt,
                            thickness_ft=exterior_thickness,
                            exterior=True,
                            room_ids=[r.id],
                        )
                    )
    return walls


def wall_length(w: Wall) -> float:
    dx = w.b.x - w.a.x
    dy = w.b.y - w.a.y
    return (dx * dx + dy * dy) ** 0.5


def opening_fits(
    wall: Wall,
    offset_ft: float,
    width_ft: float,
    end_margin_ft: float = 0.25,
) -> bool:
    """True iff an opening of `width_ft` starting at `offset_ft` along the
    wall sits inside the wall with at least `end_margin_ft` clear at each end.
    """
    L = wall_length(wall)
    return (
        offset_ft >= end_margin_ft
        and (offset_ft + width_ft) <= (L - end_margin_ft)
    )
