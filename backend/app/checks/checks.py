"""All check functions, grouped by family.

Signature of every check: ``(plan: Plan, rule: Rule) -> list[Finding]``.
A check returns zero, one or many findings.  Returning an empty list means
"nothing to report for this rule" (used by stubs); most checks return
exactly one finding per rule invocation.
"""
from __future__ import annotations

from ..geometry.shapes import (
    buildable_area,
    covered_area,
    plot_polygon,
    room_polygon,
    room_width,
    rooms_overlap,
)
from ..geometry.topology import (
    door_adjacency,
    reachable_from,
    rooms_adjacency,
)
from ..models.compliance import Finding
from ..models.plan import OpeningType, Plan, Room
from ..models.rule import Rule
from .common import (
    all_rooms,
    ensure_walls,
    finding,
    room_by_id,
    rooms_matching,
    wall_by_id,
    wall_is_exterior_from,
)

# --------- Plot-level checks (setback, coverage, FAR, height) ---------

def check_setback_min(plan: Plan, rule: Rule) -> list[Finding]:
    side = rule.params["side"]
    min_ft = float(rule.params["min_ft"])
    plot = plan.plot
    # Front setback measures covered construction only — not an open courtyard
    # and (for now) not an open car porch.
    excluded = {"lawn", "open_courtyard", "car_porch"}

    worst: tuple[float, Room] | None = None
    for r in all_rooms(plan):
        if r.type.value in excluded:
            continue
        minx, miny, maxx, maxy = room_polygon(r).bounds
        if side == "front":
            d = miny
        elif side == "rear":
            d = plot.depth_ft - maxy
        elif side == "left":
            d = minx
        elif side == "right":
            d = plot.width_ft - maxx
        else:
            return [finding(rule, "not_applicable", f"unknown side: {side}")]
        if worst is None or d < worst[0]:
            worst = (d, r)

    if worst is None:
        return [finding(rule, "not_applicable", "no built-up rooms to measure")]
    measured, room = worst
    if measured + 1e-6 >= min_ft:
        return [finding(
            rule, "pass",
            f"{side} setback is {measured:.2f} ft (min {min_ft})",
            measured=round(measured, 2), limit=min_ft,
        )]
    return [finding(
        rule, "fail",
        f"{side} setback is {measured:.2f} ft; required {min_ft} ft "
        f"(violating room: {room.name})",
        measured=round(measured, 2), limit=min_ft,
        affected={"room_ids": [str(room.id)]},
    )]


def check_ground_coverage_max(plan: Plan, rule: Rule) -> list[Finding]:
    max_pct = float(rule.params["max_pct"])
    plot_area = plan.plot.width_ft * plan.plot.depth_ft
    if plot_area <= 0:
        return [finding(rule, "not_applicable", "plot area is zero")]
    covered = covered_area(plan, floor_index=0)
    pct = 100.0 * covered / plot_area
    status = "pass" if pct <= max_pct + 1e-6 else "fail"
    return [finding(
        rule, status,
        f"Ground coverage is {pct:.1f}%; limit {max_pct}%",
        measured=round(pct, 2), limit=max_pct,
    )]


def check_far_max(plan: Plan, rule: Rule) -> list[Finding]:
    max_ratio = float(rule.params["max_ratio"])
    plot_area = plan.plot.width_ft * plan.plot.depth_ft
    if plot_area <= 0:
        return [finding(rule, "not_applicable", "plot area is zero")]
    total = sum(
        covered_area(plan, floor_index=f.index) for f in plan.floors
    )
    ratio = total / plot_area
    status = "pass" if ratio <= max_ratio + 1e-6 else "fail"
    return [finding(
        rule, status,
        f"FAR is {ratio:.2f}; limit {max_ratio}",
        measured=round(ratio, 3), limit=max_ratio,
    )]


def check_height_max(plan: Plan, rule: Rule) -> list[Finding]:
    max_ft = float(rule.params["max_ft"])
    total = sum(f.height_ft for f in plan.floors)
    status = "pass" if total <= max_ft + 1e-6 else "fail"
    return [finding(
        rule, status,
        f"Total building height is {total:.1f} ft; limit {max_ft} ft",
        measured=round(total, 2), limit=max_ft,
    )]


# --------- Room geometry checks ---------

def check_overlap_none(plan: Plan, rule: Rule) -> list[Finding]:
    tol = float(rule.params.get("tolerance_sqft", 0.1))
    bad: list[tuple[Room, Room, float]] = []
    rooms = all_rooms(plan)
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            area = rooms_overlap(a, b)
            if area > tol:
                bad.append((a, b, area))
    if not bad:
        return [finding(rule, "pass", f"no overlaps across {len(rooms)} rooms")]
    desc = "; ".join(f"{a.name} <-> {b.name} by {area:.1f} sq ft" for a, b, area in bad)
    ids = sorted({str(x.id) for a, b, _ in bad for x in (a, b)})
    return [finding(
        rule, "fail",
        f"overlapping rooms: {desc}",
        measured=round(sum(area for *_, area in bad), 2),
        limit=0.0,
        affected={"room_ids": ids},
    )]


def check_inside_buildable_area(plan: Plan, rule: Rule) -> list[Finding]:
    front = float(rule.params.get("front_setback", 0.0))
    rear = float(rule.params.get("rear_setback", 0.0))
    left = float(rule.params.get("left_setback", 0.0))
    right = float(rule.params.get("right_setback", 0.0))
    exclude = set(rule.params.get("exclude_types", ["lawn"]))
    build = buildable_area(plan.plot, front, rear, left, right)
    plot = plot_polygon(plan.plot)

    bad: list[tuple[Room, float]] = []
    for r in all_rooms(plan):
        if r.type.value in exclude:
            continue
        rp = room_polygon(r)
        outside_plot = rp.difference(plot).area
        outside_build = rp.difference(build).area
        worst = max(outside_plot, outside_build)
        if worst > 0.01:
            bad.append((r, worst))

    if not bad:
        return [finding(rule, "pass", "all rooms inside buildable area")]
    desc = "; ".join(f"{r.name} ({a:.1f} sq ft outside)" for r, a in bad)
    return [finding(
        rule, "fail",
        f"rooms outside buildable area: {desc}",
        measured=round(sum(a for _, a in bad), 2),
        limit=0.0,
        affected={"room_ids": [str(r.id) for r, _ in bad]},
    )]


def check_room_min_area(plan: Plan, rule: Rule) -> list[Finding]:
    types = rule.params.get("types", [])
    min_sqft = float(rule.params["min_sqft"])
    checked = rooms_matching(plan, types)
    if not checked:
        return [finding(rule, "not_applicable", f"no rooms of types {types}")]
    failing = [(r, room_polygon(r).area) for r in checked
               if room_polygon(r).area + 0.01 < min_sqft]
    if not failing:
        return [finding(
            rule, "pass",
            f"all {len(checked)} rooms >= {min_sqft} sq ft",
            limit=min_sqft,
        )]
    desc = "; ".join(f"{r.name} ({a:.0f} sq ft)" for r, a in failing)
    return [finding(
        rule, "fail",
        f"under minimum area: {desc}",
        measured=round(min(a for _, a in failing), 1),
        limit=min_sqft,
        affected={"room_ids": [str(r.id) for r, _ in failing]},
    )]


def check_room_min_width(plan: Plan, rule: Rule) -> list[Finding]:
    types = rule.params.get("types", [])
    min_ft = float(rule.params["min_ft"])
    checked = rooms_matching(plan, types)
    if not checked:
        return [finding(rule, "not_applicable", f"no rooms of types {types}")]
    failing = [(r, room_width(r)) for r in checked if room_width(r) + 0.01 < min_ft]
    if not failing:
        return [finding(
            rule, "pass",
            f"all {len(checked)} rooms >= {min_ft} ft wide",
            limit=min_ft,
        )]
    desc = "; ".join(f"{r.name} ({w:.1f} ft)" for r, w in failing)
    return [finding(
        rule, "fail",
        f"under minimum width: {desc}",
        measured=round(min(w for _, w in failing), 2),
        limit=min_ft,
        affected={"room_ids": [str(r.id) for r, _ in failing]},
    )]


# --------- Opening checks (windows, ventilators) ---------

def _rooms_with_opening_kind_on_exterior(
    plan: Plan, types: list[str], kinds: set[OpeningType]
) -> tuple[list[Room], list[Room]]:
    """Split matching rooms into (ok, failing) based on whether at least one
    opening of the given kinds sits on an effectively-exterior wall.
    """
    plan = ensure_walls(plan)
    rooms_by_id = room_by_id(plan)
    walls_by_id_map = wall_by_id(plan)

    checked = rooms_matching(plan, types)
    ok: list[Room] = []
    bad: list[Room] = []
    for r in checked:
        has = False
        for op in plan.openings:
            if op.kind not in kinds:
                continue
            w = walls_by_id_map.get(op.wall_id)
            if w is None or r.id not in w.room_ids:
                continue
            if wall_is_exterior_from(w, r.id, rooms_by_id):
                has = True
                break
        (ok if has else bad).append(r)
    return ok, bad


def check_room_has_exterior_window(plan: Plan, rule: Rule) -> list[Finding]:
    types = rule.params.get("types", [])
    if not rooms_matching(plan, types):
        return [finding(rule, "not_applicable", f"no rooms of types {types}")]
    _, bad = _rooms_with_opening_kind_on_exterior(
        plan, types, {OpeningType.window}
    )
    if not bad:
        return [finding(rule, "pass",
                        f"every {'/'.join(types)} has an exterior window")]
    names = ", ".join(r.name for r in bad)
    return [finding(
        rule, "fail",
        f"no exterior window: {names}",
        affected={"room_ids": [str(r.id) for r in bad]},
    )]


def check_room_ventilator_or_window(plan: Plan, rule: Rule) -> list[Finding]:
    types = rule.params.get("types", [])
    if not rooms_matching(plan, types):
        return [finding(rule, "not_applicable", f"no rooms of types {types}")]
    _, bad = _rooms_with_opening_kind_on_exterior(
        plan, types, {OpeningType.window, OpeningType.ventilator}
    )
    if not bad:
        return [finding(rule, "pass",
                        f"every {'/'.join(types)} has a window or ventilator to outside")]
    names = ", ".join(r.name for r in bad)
    return [finding(
        rule, "fail",
        f"no window/ventilator to outside: {names}",
        affected={"room_ids": [str(r.id) for r in bad]},
    )]


def check_room_window_area_ratio(plan: Plan, rule: Rule) -> list[Finding]:
    types = rule.params.get("types", [])
    min_ratio = float(rule.params["min_ratio"])
    plan = ensure_walls(plan)
    walls_by_id_map = wall_by_id(plan)
    rooms_by_id = room_by_id(plan)
    checked = rooms_matching(plan, types)
    if not checked:
        return [finding(rule, "not_applicable", f"no rooms of types {types}")]
    bad: list[tuple[Room, float]] = []
    for r in checked:
        area = room_polygon(r).area
        if area <= 0:
            continue
        win_area = 0.0
        for op in plan.openings:
            if op.kind != OpeningType.window:
                continue
            w = walls_by_id_map.get(op.wall_id)
            if w is None or r.id not in w.room_ids:
                continue
            if not wall_is_exterior_from(w, r.id, rooms_by_id):
                continue
            win_area += op.width_ft * op.height_ft
        ratio = win_area / area
        if ratio < min_ratio - 1e-6:
            bad.append((r, ratio))
    if not bad:
        return [finding(rule, "pass",
                        f"all {len(checked)} rooms meet window/floor ratio >= {min_ratio}")]
    desc = "; ".join(f"{r.name} ({ratio * 100:.1f}%)" for r, ratio in bad)
    return [finding(
        rule, "fail",
        f"window area below ratio: {desc}",
        measured=round(min(ratio for _, ratio in bad), 3),
        limit=min_ratio,
        affected={"room_ids": [str(r.id) for r, _ in bad]},
    )]


# --------- Adjacency checks ---------

def check_rooms_not_adjacent(plan: Plan, rule: Rule) -> list[Finding]:
    types_a = set(rule.params.get("types_a", []))
    types_b = set(rule.params.get("types_b", []))
    plan = ensure_walls(plan)
    adj = rooms_adjacency(plan)
    rooms = room_by_id(plan)

    violations: list[tuple[Room, Room]] = []
    reported = set()
    for a_id, neighbours in adj.items():
        a = rooms.get(_u(a_id))
        if a is None or a.type.value not in types_a:
            continue
        for b_id in neighbours:
            b = rooms.get(_u(b_id))
            if b is None or b.type.value not in types_b:
                continue
            key = tuple(sorted([str(a.id), str(b.id)]))
            if key in reported:
                continue
            reported.add(key)
            violations.append((a, b))

    if not violations:
        return [finding(rule, "pass",
                        f"no {'/'.join(types_a)} shares a wall with {'/'.join(types_b)}")]
    desc = "; ".join(f"{a.name} <-> {b.name}" for a, b in violations)
    return [finding(
        rule, "fail",
        f"adjacent rooms: {desc}",
        affected={"room_ids": sorted({str(x.id) for a, b in violations for x in (a, b)})},
    )]


def check_rooms_not_door_adjacent(plan: Plan, rule: Rule) -> list[Finding]:
    types_a = set(rule.params.get("types_a", []))
    types_b = set(rule.params.get("types_b", []))
    plan = ensure_walls(plan)
    adj = door_adjacency(plan)
    rooms = room_by_id(plan)

    violations: list[tuple[Room, Room]] = []
    reported = set()
    for a_id, neighbours in adj.items():
        a = rooms.get(_u(a_id))
        if a is None or a.type.value not in types_a:
            continue
        for b_id in neighbours:
            b = rooms.get(_u(b_id))
            if b is None or b.type.value not in types_b:
                continue
            key = tuple(sorted([str(a.id), str(b.id)]))
            if key in reported:
                continue
            reported.add(key)
            violations.append((a, b))

    if not violations:
        return [finding(rule, "pass",
                        f"no door between {'/'.join(types_a)} and {'/'.join(types_b)}")]
    desc = "; ".join(f"{a.name} <-> {b.name}" for a, b in violations)
    return [finding(
        rule, "fail",
        f"direct door between: {desc}",
        affected={"room_ids": sorted({str(x.id) for a, b in violations for x in (a, b)})},
    )]


def check_room_has_attached(plan: Plan, rule: Rule) -> list[Finding]:
    from_type = rule.params["from_type"]
    to_type = rule.params["to_type"]
    rooms = all_rooms(plan)
    source_rooms = [r for r in rooms if r.type.value == from_type]
    if not source_rooms:
        return [finding(rule, "not_applicable",
                        f"no rooms of type {from_type}")]
    bad: list[Room] = []
    for s in source_rooms:
        has = any(
            r.type.value == to_type and r.attached_to == s.id
            for r in rooms
        )
        if not has:
            bad.append(s)
    if not bad:
        return [finding(rule, "pass",
                        f"every {from_type} has an attached {to_type}")]
    names = ", ".join(r.name for r in bad)
    return [finding(
        rule, "fail",
        f"no attached {to_type}: {names}",
        affected={"room_ids": [str(r.id) for r in bad]},
    )]


# --------- Circulation checks ---------

def _entrance_room_id(plan: Plan):
    """Return the room-id of the entrance, or None if we cannot detect one.

    Convention: a door opening that lies on an exterior wall is treated as a
    main entrance.  Prefer doors on walls closest to the front (y=0).
    """
    plan = ensure_walls(plan)
    walls = wall_by_id(plan)
    candidates = []
    for op in plan.openings:
        if op.kind != OpeningType.door:
            continue
        w = walls.get(op.wall_id)
        if w is None or not w.exterior:
            continue
        mid_y = (w.a.y + w.b.y) / 2.0
        candidates.append((mid_y, w.room_ids[0]))
    if not candidates:
        return None
    candidates.sort()  # smallest y first = closest to road
    return candidates[0][1]


def check_circulation_reachable(plan: Plan, rule: Rule) -> list[Finding]:
    exclude = set(rule.params.get("exclude_types", []))
    plan = ensure_walls(plan)
    rooms = all_rooms(plan)
    entrance_id = _entrance_room_id(plan)
    if entrance_id is None:
        return [finding(
            rule, "fail",
            "no main entrance door found on any exterior wall",
            affected={"room_ids": [str(r.id) for r in rooms]},
        )]
    graph = door_adjacency(plan)
    # Also include the entrance room itself as reachable.
    reached = reachable_from(str(entrance_id), graph)
    unreachable = [
        r for r in rooms
        if str(r.id) not in reached and r.type.value not in exclude
    ]
    if not unreachable:
        return [finding(
            rule, "pass",
            "every indoor room is reachable from the entrance",
        )]
    return [finding(
        rule, "fail",
        f"{len(unreachable)} room(s) unreachable from entrance: "
        + ", ".join(r.name for r in unreachable),
        affected={"room_ids": [str(r.id) for r in unreachable]},
    )]


def check_room_near_entrance(plan: Plan, rule: Rule) -> list[Finding]:
    room_type = rule.params["room_type"]
    max_hops = int(rule.params.get("max_hops", 1))
    forbid = set(rule.params.get("forbid_through_types", []))
    plan = ensure_walls(plan)
    rooms = all_rooms(plan)
    targets = [r for r in rooms if r.type.value == room_type]
    if not targets:
        return [finding(rule, "not_applicable",
                        f"no rooms of type {room_type}")]
    entrance_id = _entrance_room_id(plan)
    if entrance_id is None:
        return [finding(
            rule, "fail",
            f"no main entrance; cannot check that {room_type} is reachable",
            affected={"room_ids": [str(r.id) for r in targets]},
        )]
    graph = door_adjacency(plan)
    rooms_by_id_map = room_by_id(plan)

    bad: list[Room] = []
    for target in targets:
        hops = _shortest_hops(
            str(entrance_id), str(target.id), graph, rooms_by_id_map, forbid,
        )
        if hops is None or hops > max_hops:
            bad.append(target)
    if not bad:
        return [finding(rule, "pass",
                        f"{room_type} reachable from entrance within {max_hops} hop(s)")]
    names = ", ".join(r.name for r in bad)
    return [finding(
        rule, "fail",
        f"{room_type} not reachable within {max_hops} hop(s) without crossing "
        f"{forbid or '{}'}: {names}",
        affected={"room_ids": [str(r.id) for r in bad]},
    )]


def _shortest_hops(start, target, graph, rooms_by_id_map, forbid_types) -> int | None:
    """BFS; returns hop count or None if target unreachable without passing
    through a room whose type is in `forbid_types`.  The start and target rooms
    themselves may be forbidden-typed without being blocked.
    """
    from collections import deque
    if start == target:
        return 0
    visited = {start}
    q = deque([(start, 0)])
    while q:
        node, dist = q.popleft()
        for n in graph.get(node, set()):
            if n in visited:
                continue
            if n == target:
                return dist + 1
            room = rooms_by_id_map.get(_u(n))
            if room is not None and room.type.value in forbid_types:
                # may not pass through
                continue
            visited.add(n)
            q.append((n, dist + 1))
    return None


def check_stair_min_width(plan: Plan, rule: Rule) -> list[Finding]:
    min_ft = float(rule.params["min_ft"])
    stairs = [s for f in plan.floors for s in f.stairs]
    if not stairs:
        return [finding(rule, "not_applicable", "no stairs in this plan")]
    bad = [s for s in stairs if s.width_ft + 1e-6 < min_ft]
    if not bad:
        return [finding(rule, "pass", f"all stairs >= {min_ft} ft")]
    return [finding(
        rule, "fail",
        f"{len(bad)} stair(s) below {min_ft} ft",
        limit=min_ft,
        measured=round(min(s.width_ft for s in bad), 2),
    )]


# --------- Parking ---------

def check_parking_present(plan: Plan, rule: Rule) -> list[Finding]:
    min_w = float(rule.params.get("min_width_ft", 8.0))
    min_d = float(rule.params.get("min_depth_ft", 15.0))
    must_touch_front = bool(rule.params.get("must_touch_front", False))
    porches = [r for r in all_rooms(plan) if r.type.value == "car_porch"]
    if not porches:
        return [finding(
            rule, "fail",
            "no car porch in the plan",
            fix_hint="Add a car porch of at least {min_w} x {min_d} ft on the road side."
                    .replace("{min_w}", str(min_w)).replace("{min_d}", str(min_d)),
        )]
    # Does any porch meet both dimensions?
    ok_dim: list = []
    for p in porches:
        minx, miny, maxx, maxy = room_polygon(p).bounds
        w = maxx - minx
        d = maxy - miny
        if (w + 1e-6 >= min_w and d + 1e-6 >= min_d) or \
           (w + 1e-6 >= min_d and d + 1e-6 >= min_w):
            ok_dim.append(p)
    if not ok_dim:
        return [finding(
            rule, "fail",
            f"car porch too small; need at least {min_w} x {min_d} ft",
            affected={"room_ids": [str(p.id) for p in porches]},
        )]
    if must_touch_front:
        touching = [p for p in ok_dim if room_polygon(p).bounds[1] <= 1e-6]
        if not touching:
            return [finding(
                rule, "fail",
                "car porch does not touch the front (road) boundary",
                affected={"room_ids": [str(p.id) for p in ok_dim]},
            )]
    return [finding(rule, "pass", f"{len(ok_dim)} suitable car porch")]


# --------- Stubs (scheduled for a later phase) ---------

def check_boundary_wall_height_max(plan: Plan, rule: Rule) -> list[Finding]:
    return [finding(
        rule, "not_applicable",
        "boundary walls are not modelled in the MVP",
    )]


def check_privacy_no_direct_sightline(plan: Plan, rule: Rule) -> list[Finding]:
    return [finding(
        rule, "not_applicable",
        "sightline check needs neighbouring-plot geometry (out of MVP scope)",
    )]


# --------- Helpers ---------

def _u(s):
    """Parse a UUID-string back to UUID."""
    from uuid import UUID
    if isinstance(s, UUID):
        return s
    try:
        return UUID(str(s))
    except Exception:
        return None
