"""Adjacency graphs between rooms.

Two graphs:
    * `rooms_adjacency` — rooms share a wall of length > tol (merely touching).
    * `door_adjacency`  — rooms are connected by a door/opening on their
                          shared wall (rely on `plan.walls` and `plan.openings`).
"""
from __future__ import annotations

from collections import defaultdict, deque

from ..config import settings
from ..models.plan import Plan
from .shapes import shared_edge_length


def rooms_adjacency(
    plan: Plan, floor_index: int = 0, tol: float | None = None
) -> dict[str, set[str]]:
    """Map room-id → set of room-ids that share a wall on the given floor."""
    if tol is None:
        tol = settings.snap_tolerance_ft
    floor = next((f for f in plan.floors if f.index == floor_index), None)
    if floor is None:
        return {}
    adj: dict[str, set[str]] = defaultdict(set)
    rooms = floor.rooms
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            if shared_edge_length(a, b, tol) > tol:
                adj[str(a.id)].add(str(b.id))
                adj[str(b.id)].add(str(a.id))
    # Ensure every room appears even if it has no neighbours.
    for r in rooms:
        adj.setdefault(str(r.id), set())
    return dict(adj)


def door_adjacency(plan: Plan, floor_index: int = 0) -> dict[str, set[str]]:
    """Map room-id → set of room-ids reachable through a door on a shared wall."""
    floor = next((f for f in plan.floors if f.index == floor_index), None)
    if floor is None:
        return {}
    room_ids = {r.id for r in floor.rooms}
    interior_wall_by_id = {w.id: w for w in plan.walls if not w.exterior}

    adj: dict[str, set[str]] = defaultdict(set)
    for op in plan.openings:
        if op.kind.value not in ("door", "opening"):
            continue
        w = interior_wall_by_id.get(op.wall_id)
        if w is None or len(w.room_ids) != 2:
            continue
        if w.room_ids[0] in room_ids and w.room_ids[1] in room_ids:
            a, b = str(w.room_ids[0]), str(w.room_ids[1])
            adj[a].add(b)
            adj[b].add(a)
    for r in floor.rooms:
        adj.setdefault(str(r.id), set())
    return dict(adj)


def reachable_from(start_room_id: str, graph: dict[str, set[str]]) -> set[str]:
    """BFS over a room graph."""
    if start_room_id not in graph:
        return set()
    seen = {start_room_id}
    q: deque[str] = deque([start_room_id])
    while q:
        r = q.popleft()
        for n in graph.get(r, set()):
            if n not in seen:
                seen.add(n)
                q.append(n)
    return seen
