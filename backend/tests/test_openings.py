"""Default-opening placement tests."""
from __future__ import annotations

from app.geometry.openings import place_default_openings
from app.geometry.walls import regenerate_walls
from app.library.retrieval import load_library
from app.models.plan import OpeningType, RoomType


def _lib(name_prefix):
    for lp in load_library():
        if lp.path.name.startswith(name_prefix):
            plan = lp.plan.model_copy(deep=True)
            plan.walls = regenerate_walls(plan)
            return plan
    raise AssertionError(f"no library plan with prefix {name_prefix!r}")


class TestPlaceDefaultOpenings:
    def test_entrance_door_added(self):
        plan = _lib("lib_01_s")
        openings = place_default_openings(plan)
        # At least one door, and its wall is on the front (y near 0).
        doors = [o for o in openings if o.kind == OpeningType.door]
        assert doors, "expected at least one door"
        walls = {str(w.id): w for w in plan.walls}
        front_doors = [o for o in doors
                       if abs((walls[str(o.wall_id)].a.y
                               + walls[str(o.wall_id)].b.y) / 2) < 1.0]
        assert front_doors, "expected a door on the front wall"

    def test_window_on_habitable_rooms(self):
        plan = _lib("lib_01_s")
        openings = place_default_openings(plan)
        windows = [o for o in openings if o.kind == OpeningType.window]
        assert len(windows) >= 2  # at least a bedroom and drawing-room window

    def test_ventilator_for_each_bath_with_exterior(self):
        plan = _lib("lib_01_s")
        openings = place_default_openings(plan)
        vents = [o for o in openings if o.kind == OpeningType.ventilator]
        baths = [r for f in plan.floors for r in f.rooms
                 if r.type in {RoomType.bathroom, RoomType.attached_bath}]
        # Some baths may be fully interior; at least one vent expected.
        assert vents, f"expected a ventilator (baths={len(baths)})"

    def test_no_walls_returns_empty(self):
        plan = _lib("lib_01_s")
        plan.walls = []
        assert place_default_openings(plan) == []

    def test_openings_offset_within_wall(self):
        from app.geometry.walls import wall_length
        plan = _lib("lib_02_s")
        openings = place_default_openings(plan)
        walls = {str(w.id): w for w in plan.walls}
        for o in openings:
            w = walls[str(o.wall_id)]
            assert 0 <= o.offset_ft <= wall_length(w) - o.width_ft + 1e-6
