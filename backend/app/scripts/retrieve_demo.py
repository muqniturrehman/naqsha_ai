"""Demo: run find_similar() on 5 hand-written briefs and print the top-3
matches with scores and feature summaries.

Usage:
    python -m app.scripts.retrieve_demo
"""
from __future__ import annotations

from ..library.retrieval import find_similar, load_library
from ..models.plan import Brief, Facing, Plot

DEMO_BRIEFS = [
    (
        "South-facing 3-bed with sehan",
        Brief(
            raw_text="5 marla, south-facing, 3 bedrooms (one master), want an open sehan.",
            bedrooms=3, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=False,
            needs_car_porch=True, needs_servant_quarter=False,
        ),
        Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S),
    ),
    (
        "East-facing 2-bed compact",
        Brief(
            raw_text="5 marla, east-facing, 2 bedrooms, simple compact layout.",
            bedrooms=2, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=True,
            needs_car_porch=True, needs_servant_quarter=False,
        ),
        Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.E),
    ),
    (
        "South-facing 3-bed with servant quarter",
        Brief(
            raw_text="5 marla, south, 3 bed with servant quarter and TV lounge.",
            bedrooms=3, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=True,
            needs_car_porch=True, needs_servant_quarter=True,
        ),
        Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S),
    ),
    (
        "North-facing 2-bed",
        Brief(
            raw_text="5 marla, north-facing, 2 bedrooms including master.",
            bedrooms=2, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=True,
            needs_car_porch=True, needs_servant_quarter=False,
        ),
        Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.N),
    ),
    (
        "West-facing 3-bed, no sehan, no servant",
        Brief(
            raw_text="5 marla, west-facing, 3 bedrooms, kitchen on the east wall.",
            bedrooms=3, bathrooms=2,
            needs_drawing_room=True, needs_tv_lounge=True,
            needs_car_porch=True, needs_servant_quarter=False,
        ),
        Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.W),
    ),
]


def main() -> None:
    library = load_library()
    print(f"Library size: {len(library)} plans\n")
    for title, brief, plot in DEMO_BRIEFS:
        print("=" * 72)
        print(f"Brief: {title}")
        print(f"  '{brief.raw_text}'")
        print(f"  Plot: {plot.width_ft:.0f} x {plot.depth_ft:.0f} ft, "
              f"facing {plot.facing.value}; "
              f"bedrooms={brief.bedrooms}, baths={brief.bathrooms}, "
              f"servant={brief.needs_servant_quarter}")
        print()
        matches = find_similar(brief, plot, k=3, library=library)
        for rank, m in enumerate(matches, start=1):
            f = m.features
            print(f"  #{rank}  score={m.score:5.2f}  {m.path.name}")
            print(f"       facing={f.facing}, beds={f.bedrooms}, "
                  f"baths={f.bathrooms}, "
                  f"sehan={f.has_sehan}, servant={f.has_servant_quarter}, "
                  f"kitchen={f.kitchen_position}")
        print()


if __name__ == "__main__":
    main()
