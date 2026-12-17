"""Retrieval-ranking tests on hand-written briefs."""
from __future__ import annotations

from app.library.retrieval import find_similar, load_library
from app.models.plan import Brief, Facing, Plot

LIBRARY = load_library()   # module-level cache; small enough


def _brief(**kw) -> Brief:
    return Brief(**kw)


def _plot(facing=Facing.S, width=25.0, depth=45.0) -> Plot:
    return Plot(width_ft=width, depth_ft=depth, facing=facing)


def _names(matches) -> list[str]:
    return [m.path.name for m in matches]


class TestFindSimilar:
    def test_south_sehan_prefers_sehan_plans(self):
        brief = _brief(
            raw_text="5 marla, south-facing, 2 bedrooms, want an open sehan.",
            bedrooms=2, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=True,
            needs_car_porch=True, needs_servant_quarter=False,
            needs_sehan=True,
        )
        top = find_similar(brief, _plot(Facing.S), k=3, library=LIBRARY)
        names = _names(top)
        # Best match must be south-facing and have a sehan.  lib_02 is that.
        assert names[0] == "lib_02_s_2bed_sehan.json"

    def test_east_2bed_compact(self):
        brief = _brief(
            raw_text="5 marla, east-facing, 2 bedrooms, simple compact layout.",
            bedrooms=2, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=True,
            needs_car_porch=True, needs_servant_quarter=False,
        )
        top = find_similar(brief, _plot(Facing.E), k=3, library=LIBRARY)
        assert top[0].path.name == "lib_07_e_2bed_guest_bath.json"

    def test_three_bed_request_pulls_three_bed_plan_to_top(self):
        brief = _brief(
            raw_text="5 marla, south, 3 bed.",
            bedrooms=3, bathrooms=2,
            needs_drawing_room=False, needs_tv_lounge=True,
            needs_car_porch=True, needs_servant_quarter=False,
        )
        top = find_similar(brief, _plot(Facing.S), k=3, library=LIBRARY)
        assert top[0].path.name == "lib_13_s_3bed_guest_room.json"

    def test_returns_requested_k(self):
        brief = _brief()
        top = find_similar(brief, _plot(), k=5, library=LIBRARY)
        assert len(top) == 5

    def test_sorted_by_score(self):
        brief = _brief()
        top = find_similar(brief, _plot(), k=10, library=LIBRARY)
        scores = [m.score for m in top]
        assert scores == sorted(scores)

    def test_north_2bed_prefers_matching_facing(self):
        brief = _brief(
            raw_text="5 marla, north-facing, 2 bedrooms.",
            bedrooms=2, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=True,
            needs_car_porch=True, needs_servant_quarter=False,
        )
        top = find_similar(brief, _plot(Facing.N), k=3, library=LIBRARY)
        assert top[0].path.name == "lib_04_n_2bed_east_kitchen.json"
