"""One passing and one failing test per registered check_type.

Each test builds a minimal Plan by hand and dispatches directly via the
registry (skipping the engine / YAML loader).  These tests pin the
semantics of each check independently of the rule file content.
"""
from __future__ import annotations

from uuid import uuid4

from app.checks.registry import known_check_types, run_check
from app.geometry.walls import regenerate_walls
from app.models.plan import (
    Brief,
    Facing,
    Floor,
    Meta,
    OpeningType,
    Plan,
    Plot,
    Point,
    Polygon,
    Room,
    RoomType,
    Stair,
)
from app.models.rule import AppliesTo, Rule, RuleKind, Severity
from tests._openings_helper import add_exterior_opening, add_interior_door

# ---------- Builders ----------

def rect(name: str, type_: RoomType, x1, y1, x2, y2,
         attached_to=None) -> Room:
    return Room(
        id=uuid4(), type=type_, name=name,
        polygon=Polygon(outer=[
            Point(x=x1, y=y1), Point(x=x2, y=y1),
            Point(x=x2, y=y2), Point(x=x1, y=y2),
        ]),
        attached_to=attached_to,
    )


def plan_of(rooms: list[Room], *, width=25.0, depth=45.0,
            stairs: list[Stair] | None = None) -> Plan:
    return Plan(
        meta=Meta(plan_id=uuid4(), brief=Brief()),
        plot=Plot(width_ft=width, depth_ft=depth, facing=Facing.S),
        floors=[Floor(index=0, rooms=rooms, stairs=stairs or [])],
    )


def rule(check_type: str, params: dict | None = None, *,
         kind: RuleKind = RuleKind.bylaw, severity: Severity = Severity.error,
         verified: bool = True) -> Rule:
    return Rule(
        id=f"test.{check_type}",
        title=f"test {check_type}",
        kind=kind,
        applies_to=AppliesTo(),
        check_type=check_type,
        params=params or {},
        severity=severity,
        verified=verified,
    )


def one(findings: list) -> dict:
    assert len(findings) == 1, f"expected one finding, got {len(findings)}"
    return findings[0].status


# ---------- Registry sanity ----------

def test_every_registered_check_has_a_test():
    """Guard rail: adding a new check_type means adding a test class below."""
    tested = {
        "setback_min", "ground_coverage_max", "far_max", "height_max",
        "boundary_wall_height_max", "room_min_area", "room_min_width",
        "overlap_none", "inside_buildable_area",
        "room_has_exterior_window", "room_ventilator_or_window",
        "room_window_area_ratio",
        "rooms_not_adjacent", "rooms_not_door_adjacent", "room_has_attached",
        "circulation_reachable", "room_near_entrance", "stair_min_width",
        "parking_present", "privacy_no_direct_sightline",
    }
    assert tested == known_check_types(), (
        f"missing: {known_check_types() - tested}; extra: {tested - known_check_types()}"
    )


# ---------- Setback / coverage / FAR / height ----------

class TestSetbackMin:
    def test_pass(self):
        # Room starts at y=6, front setback must be ≥ 5.
        rooms = [rect("r", RoomType.bedroom, 0, 6, 10, 20)]
        r = rule("setback_min", {"side": "front", "min_ft": 5.0})
        assert one(run_check(r, plan_of(rooms))) == "pass"

    def test_fail(self):
        # Room touches y=0, front setback is 0 < 5.
        rooms = [rect("r", RoomType.bedroom, 0, 0, 10, 20)]
        r = rule("setback_min", {"side": "front", "min_ft": 5.0})
        assert one(run_check(r, plan_of(rooms))) == "fail"


class TestGroundCoverageMax:
    def test_pass(self):
        rooms = [rect("r", RoomType.bedroom, 0, 0, 10, 10)]  # 100 sq ft
        # 100/1125 = 8.9% << 50%
        r = rule("ground_coverage_max", {"max_pct": 50.0})
        assert one(run_check(r, plan_of(rooms))) == "pass"

    def test_fail(self):
        rooms = [rect("r", RoomType.bedroom, 0, 0, 25, 45)]  # 1125, fills plot
        r = rule("ground_coverage_max", {"max_pct": 50.0})
        assert one(run_check(r, plan_of(rooms))) == "fail"


class TestFarMax:
    def test_pass(self):
        rooms = [rect("r", RoomType.bedroom, 0, 0, 10, 10)]
        r = rule("far_max", {"max_ratio": 1.0})
        assert one(run_check(r, plan_of(rooms))) == "pass"

    def test_fail(self):
        # Floor covers whole plot → ratio 1.0, with a 2-floor plan FAR = 2.0.
        rooms0 = [rect("a", RoomType.bedroom, 0, 0, 25, 45)]
        rooms1 = [rect("b", RoomType.bedroom, 0, 0, 25, 45)]
        plan = Plan(
            meta=Meta(plan_id=uuid4(), brief=Brief()),
            plot=Plot(width_ft=25, depth_ft=45, facing=Facing.S),
            floors=[Floor(index=0, rooms=rooms0),
                    Floor(index=1, rooms=rooms1)],
        )
        r = rule("far_max", {"max_ratio": 1.0})
        assert one(run_check(r, plan)) == "fail"


class TestHeightMax:
    def test_pass(self):
        rooms = [rect("r", RoomType.bedroom, 0, 0, 10, 10)]
        r = rule("height_max", {"max_ft": 38.0})
        assert one(run_check(r, plan_of(rooms))) == "pass"  # one 10-ft floor

    def test_fail(self):
        plan = Plan(
            meta=Meta(plan_id=uuid4(), brief=Brief()),
            plot=Plot(width_ft=25, depth_ft=45, facing=Facing.S),
            floors=[Floor(index=i, rooms=[rect(f"r{i}", RoomType.bedroom, 0, 0, 10, 10)])
                    for i in range(5)],
        )
        r = rule("height_max", {"max_ft": 38.0})  # 5*10 = 50 > 38
        assert one(run_check(r, plan)) == "fail"


class TestBoundaryWallHeightMax:
    def test_always_not_applicable(self):
        rooms = [rect("r", RoomType.bedroom, 0, 0, 10, 10)]
        r = rule("boundary_wall_height_max", {"max_ft": 7.0})
        assert one(run_check(r, plan_of(rooms))) == "not_applicable"


# ---------- Room-level geometry ----------

class TestRoomMinArea:
    def test_pass(self):
        rooms = [rect("bed", RoomType.bedroom, 0, 0, 10, 10)]  # 100
        r = rule("room_min_area",
                 {"types": ["bedroom"], "min_sqft": 80.0})
        assert one(run_check(r, plan_of(rooms))) == "pass"

    def test_fail(self):
        rooms = [rect("bed", RoomType.bedroom, 0, 0, 7, 7)]  # 49
        r = rule("room_min_area",
                 {"types": ["bedroom"], "min_sqft": 80.0})
        assert one(run_check(r, plan_of(rooms))) == "fail"


class TestRoomMinWidth:
    def test_pass(self):
        rooms = [rect("bed", RoomType.bedroom, 0, 0, 10, 20)]
        r = rule("room_min_width",
                 {"types": ["bedroom"], "min_ft": 8.0})
        assert one(run_check(r, plan_of(rooms))) == "pass"

    def test_fail(self):
        rooms = [rect("bed", RoomType.bedroom, 0, 0, 5, 20)]  # width 5
        r = rule("room_min_width",
                 {"types": ["bedroom"], "min_ft": 8.0})
        assert one(run_check(r, plan_of(rooms))) == "fail"


class TestOverlapNone:
    def test_pass(self):
        rooms = [
            rect("a", RoomType.bedroom, 0, 0, 10, 10),
            rect("b", RoomType.bedroom, 10, 0, 20, 10),  # adjacent, no overlap
        ]
        r = rule("overlap_none")
        assert one(run_check(r, plan_of(rooms))) == "pass"

    def test_fail(self):
        rooms = [
            rect("a", RoomType.bedroom, 0, 0, 10, 10),
            rect("b", RoomType.bedroom, 5, 5, 15, 15),  # 25 sq ft overlap
        ]
        r = rule("overlap_none")
        assert one(run_check(r, plan_of(rooms))) == "fail"


class TestInsideBuildableArea:
    def test_pass(self):
        rooms = [rect("r", RoomType.bedroom, 1, 1, 10, 10)]
        r = rule("inside_buildable_area")
        assert one(run_check(r, plan_of(rooms))) == "pass"

    def test_fail_outside_plot(self):
        # Room extends past plot (x=25, y=45)
        rooms = [rect("r", RoomType.bedroom, 20, 40, 30, 50)]
        r = rule("inside_buildable_area")
        assert one(run_check(r, plan_of(rooms))) == "fail"

    def test_fail_inside_setback_zone(self):
        # Plot 25×45, 5 ft front setback, room sits at y=2 inside the setback.
        rooms = [rect("r", RoomType.bedroom, 0, 2, 10, 10)]
        r = rule("inside_buildable_area", {"front_setback": 5.0})
        assert one(run_check(r, plan_of(rooms))) == "fail"


# ---------- Opening / habitability ----------

def _plan_bedroom_with_window(side: str, kind: OpeningType):
    rooms = [rect("Bed", RoomType.bedroom, 0, 0, 10, 10)]
    plan = plan_of(rooms)
    plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
    return add_exterior_opening(plan, "Bed", side, kind)


class TestRoomHasExteriorWindow:
    def test_pass(self):
        plan = _plan_bedroom_with_window("N", OpeningType.window)
        r = rule("room_has_exterior_window", {"types": ["bedroom"]})
        assert one(run_check(r, plan)) == "pass"

    def test_fail_no_window(self):
        rooms = [rect("Bed", RoomType.bedroom, 0, 0, 10, 10)]
        r = rule("room_has_exterior_window", {"types": ["bedroom"]})
        assert one(run_check(r, plan_of(rooms))) == "fail"

    def test_fail_only_ventilator(self):
        plan = _plan_bedroom_with_window("N", OpeningType.ventilator)
        r = rule("room_has_exterior_window", {"types": ["bedroom"]})
        assert one(run_check(r, plan)) == "fail"

    def test_pass_wall_facing_sehan(self):
        # Bedroom shares a wall with an open_courtyard; window on that wall counts.
        rooms = [
            rect("Bed", RoomType.bedroom, 0, 0, 10, 10),
            rect("Sehan", RoomType.open_courtyard, 10, 0, 20, 10),
        ]
        plan = plan_of(rooms)
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
        plan = add_exterior_opening(plan, "Bed", "E", OpeningType.window)
        r = rule("room_has_exterior_window", {"types": ["bedroom"]})
        assert one(run_check(r, plan)) == "pass"


class TestRoomVentilatorOrWindow:
    def test_pass_ventilator(self):
        plan = _plan_bedroom_with_window("N", OpeningType.ventilator)
        # Pretend this is a bath for the rule
        r = rule("room_ventilator_or_window", {"types": ["bedroom"]})
        assert one(run_check(r, plan)) == "pass"

    def test_fail(self):
        rooms = [rect("Bath", RoomType.bathroom, 0, 0, 5, 5)]
        r = rule("room_ventilator_or_window",
                 {"types": ["bathroom"]})
        assert one(run_check(r, plan_of(rooms))) == "fail"


class TestRoomWindowAreaRatio:
    def test_pass(self):
        # 10×10 bedroom = 100 sq ft; one 4×4 window = 16 sq ft; 16% > 10%.
        rooms = [rect("Bed", RoomType.bedroom, 0, 0, 10, 10)]
        plan = plan_of(rooms)
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
        plan = add_exterior_opening(
            plan, "Bed", "N", OpeningType.window,
            width_ft=4.0, height_ft=4.0,
        )
        r = rule("room_window_area_ratio",
                 {"types": ["bedroom"], "min_ratio": 0.10})
        assert one(run_check(r, plan)) == "pass"

    def test_fail(self):
        rooms = [rect("Bed", RoomType.bedroom, 0, 0, 10, 10)]
        plan = plan_of(rooms)
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
        plan = add_exterior_opening(
            plan, "Bed", "N", OpeningType.window,
            width_ft=2.0, height_ft=2.0,  # 4 / 100 = 4% < 10%
        )
        r = rule("room_window_area_ratio",
                 {"types": ["bedroom"], "min_ratio": 0.10})
        assert one(run_check(r, plan)) == "fail"


# ---------- Adjacency ----------

class TestRoomsNotAdjacent:
    def test_pass(self):
        # Kitchen and bath separated by a lobby.
        rooms = [
            rect("K", RoomType.kitchen, 0, 0, 10, 10),
            rect("L", RoomType.lobby, 10, 0, 15, 10),
            rect("B", RoomType.bathroom, 15, 0, 20, 10),
        ]
        plan = plan_of(rooms)
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
        r = rule("rooms_not_adjacent",
                 {"types_a": ["kitchen"], "types_b": ["bathroom"]})
        assert one(run_check(r, plan)) == "pass"

    def test_fail(self):
        rooms = [
            rect("K", RoomType.kitchen, 0, 0, 10, 10),
            rect("B", RoomType.bathroom, 10, 0, 20, 10),   # share x=10 wall
        ]
        plan = plan_of(rooms)
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
        r = rule("rooms_not_adjacent",
                 {"types_a": ["kitchen"], "types_b": ["bathroom"]})
        assert one(run_check(r, plan)) == "fail"


class TestRoomsNotDoorAdjacent:
    def test_pass_wall_shared_but_no_door(self):
        rooms = [
            rect("K", RoomType.kitchen, 0, 0, 10, 10),
            rect("Bed", RoomType.bedroom, 10, 0, 20, 10),
        ]
        plan = plan_of(rooms)
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
        # No door → no door adjacency.
        r = rule("rooms_not_door_adjacent",
                 {"types_a": ["bedroom"], "types_b": ["kitchen"]})
        assert one(run_check(r, plan)) == "pass"

    def test_fail_direct_door(self):
        rooms = [
            rect("K", RoomType.kitchen, 0, 0, 10, 10),
            rect("Bed", RoomType.bedroom, 10, 0, 20, 10),
        ]
        plan = plan_of(rooms)
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
        plan = add_interior_door(plan, "K", "Bed")
        r = rule("rooms_not_door_adjacent",
                 {"types_a": ["bedroom"], "types_b": ["kitchen"]})
        assert one(run_check(r, plan)) == "fail"


class TestRoomHasAttached:
    def test_pass(self):
        master = rect("M", RoomType.master_bedroom, 0, 0, 10, 10)
        bath = rect("MB", RoomType.attached_bath, 10, 0, 15, 10, attached_to=master.id)
        plan = plan_of([master, bath])
        r = rule("room_has_attached",
                 {"from_type": "master_bedroom", "to_type": "attached_bath"})
        assert one(run_check(r, plan)) == "pass"

    def test_fail(self):
        master = rect("M", RoomType.master_bedroom, 0, 0, 10, 10)
        plan = plan_of([master])
        r = rule("room_has_attached",
                 {"from_type": "master_bedroom", "to_type": "attached_bath"})
        assert one(run_check(r, plan)) == "fail"


# ---------- Circulation ----------

def _plan_with_entrance(rooms: list[Room], entrance_room_name: str) -> Plan:
    """Return a plan with walls regenerated and a main entrance door on the
    south exterior wall of the named room (which must touch y=0).
    """
    plan = plan_of(rooms)
    plan = plan.model_copy(update={"walls": regenerate_walls(plan)})
    return add_exterior_opening(
        plan, entrance_room_name, "S", OpeningType.door,
        width_ft=3.5, height_ft=7.0, sill_ft=0.0,
    )


class TestCirculationReachable:
    def test_pass(self):
        rooms = [
            rect("Drawing", RoomType.drawing_room, 0, 0, 10, 10),
            rect("Bed", RoomType.bedroom, 10, 0, 20, 10),
        ]
        plan = _plan_with_entrance(rooms, "Drawing")
        plan = add_interior_door(plan, "Drawing", "Bed")
        r = rule("circulation_reachable", {"exclude_types": []})
        assert one(run_check(r, plan)) == "pass"

    def test_fail_isolated_room(self):
        rooms = [
            rect("Drawing", RoomType.drawing_room, 0, 0, 10, 10),
            rect("Bed", RoomType.bedroom, 10, 0, 20, 10),
        ]
        plan = _plan_with_entrance(rooms, "Drawing")
        # No door between Drawing and Bed → Bed isolated.
        r = rule("circulation_reachable", {"exclude_types": []})
        assert one(run_check(r, plan)) == "fail"


class TestRoomNearEntrance:
    def test_pass_zero_hops(self):
        # Drawing room IS the entrance.
        rooms = [
            rect("Drawing", RoomType.drawing_room, 0, 0, 10, 10),
        ]
        plan = _plan_with_entrance(rooms, "Drawing")
        r = rule("room_near_entrance",
                 {"room_type": "drawing_room", "max_hops": 1,
                  "forbid_through_types": ["bedroom"]})
        assert one(run_check(r, plan)) == "pass"

    def test_fail_only_via_bedroom(self):
        # Drawing room is behind a bedroom; max_hops=2 but forbid through bedroom.
        rooms = [
            rect("Entry", RoomType.lobby, 0, 0, 10, 10),
            rect("Bed", RoomType.bedroom, 10, 0, 20, 10),
            rect("Drawing", RoomType.drawing_room, 20, 0, 30, 10),
        ]
        plan = _plan_with_entrance(rooms, "Entry")
        plan = add_interior_door(plan, "Entry", "Bed")
        plan = add_interior_door(plan, "Bed", "Drawing")
        r = rule("room_near_entrance",
                 {"room_type": "drawing_room", "max_hops": 3,
                  "forbid_through_types": ["bedroom"]})
        assert one(run_check(r, plan)) == "fail"


class TestStairMinWidth:
    def test_pass(self):
        stair = Stair(
            id=uuid4(),
            polygon=Polygon(outer=[
                Point(x=0, y=0), Point(x=4, y=0),
                Point(x=4, y=10), Point(x=0, y=10),
            ]),
            width_ft=3.5, connects_floors=(0, 1),
        )
        plan = plan_of([], stairs=[stair])
        r = rule("stair_min_width", {"min_ft": 3.0})
        assert one(run_check(r, plan)) == "pass"

    def test_fail(self):
        stair = Stair(
            id=uuid4(),
            polygon=Polygon(outer=[
                Point(x=0, y=0), Point(x=2, y=0),
                Point(x=2, y=10), Point(x=0, y=10),
            ]),
            width_ft=2.0, connects_floors=(0, 1),
        )
        plan = plan_of([], stairs=[stair])
        r = rule("stair_min_width", {"min_ft": 3.0})
        assert one(run_check(r, plan)) == "fail"


# ---------- Parking ----------

class TestParkingPresent:
    def test_pass(self):
        rooms = [rect("CP", RoomType.car_porch, 0, 0, 10, 15)]
        r = rule("parking_present",
                 {"min_width_ft": 8.0, "min_depth_ft": 12.0})
        assert one(run_check(r, plan_of(rooms))) == "pass"

    def test_fail_too_small(self):
        rooms = [rect("CP", RoomType.car_porch, 0, 0, 5, 5)]
        r = rule("parking_present",
                 {"min_width_ft": 8.0, "min_depth_ft": 12.0})
        assert one(run_check(r, plan_of(rooms))) == "fail"

    def test_fail_missing(self):
        rooms = [rect("Bed", RoomType.bedroom, 0, 0, 10, 10)]
        r = rule("parking_present",
                 {"min_width_ft": 8.0, "min_depth_ft": 12.0})
        assert one(run_check(r, plan_of(rooms))) == "fail"

    def test_fail_not_on_front(self):
        # 10×15 porch, big enough, but far from the road (y>0).
        rooms = [rect("CP", RoomType.car_porch, 0, 20, 10, 35)]
        r = rule("parking_present",
                 {"min_width_ft": 8.0, "min_depth_ft": 12.0,
                  "must_touch_front": True})
        assert one(run_check(r, plan_of(rooms))) == "fail"


# ---------- Stubs ----------

class TestPrivacyStub:
    def test_always_not_applicable(self):
        rooms = [rect("r", RoomType.bedroom, 0, 0, 10, 10)]
        r = rule("privacy_no_direct_sightline")
        assert one(run_check(r, plan_of(rooms))) == "not_applicable"
