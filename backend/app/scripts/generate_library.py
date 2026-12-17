"""Generate the ~15 'team-drawn synthetic' library plans for 25x45 ft plots.

Each layout is a terse Python spec that this script turns into a Plan JSON
file.  Running the script is idempotent: it overwrites the targets under
plan_library/ with the same deterministic UUIDs every run.

Usage:
    python -m app.scripts.generate_library
"""
from __future__ import annotations

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

LIBRARY_DIR = Path(__file__).resolve().parents[3] / "plan_library"

# ---------- Base layouts ----------
#   Each room: (name, room_type, x1, y1, x2, y2[, attached_to_room_name])
#   Coordinates are decimal feet on a 25x45 plot; road at y=0.
#
#   Realistic Lahore 5-marla ground floors (Dec 2026 rework):
#   - 5 ft open front strip (lawn) beside a 10x17 ft car porch that fits a car,
#   - 4 ft open rear strip (back yard), so the provisional setbacks pass,
#   - a 4 ft wide stair to the roof / first floor,
#   - two bedrooms on the ground floor (a 25x45 plot cannot fit three
#     habitable bedrooms plus drawing room on one floor with setbacks;
#     the usual Lahore answer is a second storey).

LAYOUT_A = [  # 2 bed + drawing room, kitchen on the east side
    ("Car Porch",      "car_porch",      0,  0, 10, 17),
    ("Drawing Room",   "drawing_room",  10,  5, 25, 17),
    ("Stair",          "stair",          0, 17,  4, 29),
    ("TV Lounge",      "tv_lounge",      4, 17, 15, 29),
    ("Kitchen",        "kitchen",       15, 17, 25, 24),
    ("Store",          "store",         15, 24, 25, 29),
    ("Bedroom",        "bedroom",        0, 29,  9, 41),
    ("Lobby",          "lobby",          9, 29, 13, 36),
    ("Common Bath",    "bathroom",       9, 36, 13, 41),
    ("Master Bedroom", "master_bedroom",13, 29, 25, 37),
    ("Master Bath",    "attached_bath", 13, 37, 25, 41, "Master Bedroom"),
]

LAYOUT_B = [  # 2 bed with a sehan (open courtyard) lighting the middle
    ("Car Porch",      "car_porch",      0,  0, 10, 17),
    ("Drawing Room",   "drawing_room",  10,  5, 25, 17),
    ("Stair",          "stair",          0, 17,  4, 28),
    ("TV Lounge",      "tv_lounge",      4, 17, 14, 28),
    ("Kitchen",        "kitchen",       14, 17, 25, 22),
    ("Sehan",          "open_courtyard",14, 22, 25, 31),
    ("Bedroom",        "bedroom",        0, 28,  9, 37),
    ("Bath",           "attached_bath",  0, 37,  9, 41, "Bedroom"),
    ("Lobby",          "lobby",          9, 28, 14, 31),
    ("Master Bath",    "attached_bath",  9, 31, 14, 41, "Master Bedroom"),
    ("Master Bedroom", "master_bedroom",14, 31, 25, 41),
]

LAYOUT_C = [  # 2 bed, porch on the east, guest bath by the drawing room
    ("Guest Bath",     "attached_bath",  0,  5,  5, 10, "Drawing Room"),
    ("Lobby",          "lobby",          0, 10,  5, 16),
    ("Drawing Room",   "drawing_room",   5,  5, 15, 16),
    ("Car Porch",      "car_porch",     15,  0, 25, 18),
    ("Kitchen",        "kitchen",        0, 16,  8, 24),
    ("Dining",         "dining",         8, 16, 15, 24),
    ("Entry Lobby",    "lobby",         15, 18, 21, 24),
    ("Stair",          "stair",         21, 18, 25, 30),
    ("TV Lounge",      "tv_lounge",      0, 24, 21, 30),
    ("Master Bedroom", "master_bedroom", 0, 30, 11, 41),
    ("Passage",        "lobby",         11, 30, 16, 34),
    ("Master Bath",    "attached_bath", 11, 34, 16, 41, "Master Bedroom"),
    ("Bedroom",        "bedroom",       16, 30, 25, 41),
]

LAYOUT_D = [  # 3 bed: front guest bedroom instead of a drawing room
    ("Car Porch",      "car_porch",      0,  0, 10, 17),
    ("Guest Bedroom",  "bedroom",       10,  5, 25, 17),
    ("Stair",          "stair",          0, 17,  4, 29),
    ("TV Lounge",      "tv_lounge",      4, 17, 15, 29),
    ("Kitchen",        "kitchen",       15, 17, 25, 24),
    ("Store",          "store",         15, 24, 25, 29),
    ("Bedroom",        "bedroom",        0, 29,  9, 41),
    ("Lobby",          "lobby",          9, 29, 13, 36),
    ("Common Bath",    "bathroom",       9, 36, 13, 41),
    ("Master Bedroom", "master_bedroom",13, 29, 25, 37),
    ("Master Bath",    "attached_bath", 13, 37, 25, 41, "Master Bedroom"),
]

LAYOUT_E = [  # 2 bed with a prayer room instead of the store
    ("Car Porch",      "car_porch",      0,  0, 10, 17),
    ("Drawing Room",   "drawing_room",  10,  5, 25, 17),
    ("Stair",          "stair",          0, 17,  4, 29),
    ("TV Lounge",      "tv_lounge",      4, 17, 15, 29),
    ("Kitchen",        "kitchen",       15, 17, 25, 24),
    ("Prayer Room",    "prayer_room",   15, 24, 25, 29),
    ("Bedroom",        "bedroom",        0, 29,  9, 41),
    ("Lobby",          "lobby",          9, 29, 13, 36),
    ("Common Bath",    "bathroom",       9, 36, 13, 41),
    ("Master Bedroom", "master_bedroom",13, 29, 25, 37),
    ("Master Bath",    "attached_bath", 13, 37, 25, 41, "Master Bedroom"),
]


# ---------- Spec list ----------
#   (lib_id_short, layout, facing, bedroom_count, bathroom_count, extras_note)

SPECS = [
    ("lib_01_s_2bed_east_kitchen",  LAYOUT_A, "S", 2, 2, "east-wall kitchen"),
    ("lib_02_s_2bed_sehan",         LAYOUT_B, "S", 2, 2, "with sehan courtyard"),
    ("lib_03_s_2bed_guest_bath",  LAYOUT_C, "S", 2, 2, "guest bath by the drawing room"),
    ("lib_04_n_2bed_east_kitchen",  LAYOUT_A, "N", 2, 2, "north-facing variant"),
    ("lib_05_n_2bed_sehan",         LAYOUT_B, "N", 2, 2, "north-facing with sehan"),
    ("lib_06_n_2bed_guest_bath",  LAYOUT_C, "N", 2, 2, "north-facing compact"),
    # East-facing: the guest-bath layout is listed first so it wins ties.
    ("lib_07_e_2bed_guest_bath",    LAYOUT_C, "E", 2, 2, "east-facing, guest bath"),
    ("lib_08_e_2bed_sehan",         LAYOUT_B, "E", 2, 2, "east-facing with sehan"),
    ("lib_09_e_2bed_east_kitchen",  LAYOUT_A, "E", 2, 2, "east-facing variant"),
    ("lib_10_w_2bed_east_kitchen",  LAYOUT_A, "W", 2, 2, "west-facing variant"),
    ("lib_11_w_2bed_sehan",         LAYOUT_B, "W", 2, 2, "west-facing with sehan"),
    ("lib_12_w_2bed_guest_bath",  LAYOUT_C, "W", 2, 2, "west-facing compact"),
    ("lib_13_s_3bed_guest_room",    LAYOUT_D, "S", 3, 2, "3-bed with front guest bedroom"),
    ("lib_14_s_2bed_prayer",        LAYOUT_E, "S", 2, 2, "2-bed with prayer room"),
    ("lib_15_e_3bed_guest_room",    LAYOUT_D, "E", 3, 2, "east-facing 3-bed with guest bedroom"),
]


# ---------- Generator ----------

def _uuid(lib_id: str, kind: str, index: int = 0):
    return str(uuid5(NAMESPACE_URL, f"naqsha-library|{lib_id}|{kind}|{index}"))


def _build_plan(lib_id: str, layout, facing: str,
                bedrooms: int, bathrooms: int, note: str) -> dict:
    # First pass: build rooms without attached_to so we can look up ids by name.
    rooms_by_name: dict[str, str] = {}
    room_dicts = []
    for i, row in enumerate(layout):
        name, rtype, x1, y1, x2, y2 = row[:6]
        attached_to_name = row[6] if len(row) > 6 else None
        rid = _uuid(lib_id, "room", i)
        rooms_by_name[name] = rid
        room_dicts.append({
            "id": rid,
            "type": rtype,
            "name": name,
            "polygon": {
                "outer": [
                    {"x": float(x1), "y": float(y1)},
                    {"x": float(x2), "y": float(y1)},
                    {"x": float(x2), "y": float(y2)},
                    {"x": float(x1), "y": float(y2)},
                ],
                "holes": [],
            },
            "_attached_to_name": attached_to_name,
        })
    # Second pass: fill attached_to by name lookup.
    for r in room_dicts:
        if r["_attached_to_name"]:
            r["attached_to"] = rooms_by_name[r["_attached_to_name"]]
        r.pop("_attached_to_name")

    has_lounge = any(r["type"] == "tv_lounge" for r in room_dicts)
    has_servant = any(r["type"] == "servant_quarter" for r in room_dicts)

    return {
        "meta": {
            "plan_id": _uuid(lib_id, "plan"),
            "version": 1,
            "created_by": "library",
            "created_at": "2026-12-16T00:00:00+00:00",
            "brief": {
                "raw_text": f"5 marla, {bedrooms} bed, {note}.",
                "bedrooms": bedrooms,
                "bathrooms": bathrooms,
                "needs_drawing_room": True,
                "needs_tv_lounge": has_lounge,
                "needs_car_porch": True,
                "needs_servant_quarter": has_servant,
                "floors": 1,
                "extras": {"source": "team-drawn synthetic examples"},
            },
            "note": "Pre-design aid — not an approved drawing.",
        },
        "plot": {
            "width_ft": 25.0,
            "depth_ft": 45.0,
            "facing": facing,
            "road_sides": ["front"],
            "society": None,
            "authority": "LDA",
        },
        "floors": [
            {"index": 0, "height_ft": 10.0, "rooms": room_dicts, "stairs": []}
        ],
        "walls": [],
        "openings": [],
        "furniture": [],
    }


def main() -> None:
    LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
    for lib_id, layout, facing, beds, baths, note in SPECS:
        plan = _build_plan(lib_id, layout, facing, beds, baths, note)
        out = LIBRARY_DIR / f"{lib_id}.json"
        out.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {out}")


if __name__ == "__main__":
    main()
