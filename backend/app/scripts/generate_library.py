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

LAYOUT_A = [
    ("Car Porch",      "car_porch",      0,  0, 10, 12),
    ("Drawing Room",   "drawing_room",  10,  0, 25, 12),
    ("Lobby",          "lobby",          0, 12,  8, 22),
    ("Dining",         "dining",         8, 12, 16, 22),
    ("Kitchen",        "kitchen",       16, 12, 25, 22),
    ("Common Bath",    "bathroom",       0, 22,  8, 28),
    ("Store",          "store",          8, 22, 16, 28),
    ("TV Lounge",      "tv_lounge",     16, 22, 25, 28),
    ("Bedroom 1",      "bedroom",        0, 28, 12, 37),
    ("Master Bedroom", "master_bedroom",12, 28, 25, 40),
    ("Bedroom 2",      "bedroom",        0, 37, 12, 45),
    ("Master Bath",    "attached_bath", 12, 40, 25, 45, "Master Bedroom"),
]

LAYOUT_B = [  # with sehan (open courtyard)
    ("Car Porch",      "car_porch",      0,  0, 10, 15),
    ("Drawing Room",   "drawing_room",  10,  0, 25, 15),
    ("Lobby",          "lobby",          0, 15,  7, 30),
    ("Sehan",          "open_courtyard", 7, 15, 18, 25),
    ("Kitchen",        "kitchen",       18, 15, 25, 25),
    ("Dining",         "dining",         7, 25, 18, 30),
    ("Store",          "store",         18, 25, 25, 30),
    ("Bedroom 1",      "bedroom",        0, 30, 12, 38),
    ("Master Bedroom", "master_bedroom",12, 30, 25, 38),
    ("Common Bath",    "bathroom",       0, 38,  7, 45),
    ("Bedroom 2",      "bedroom",        7, 38, 16, 45),
    ("Master Bath",    "attached_bath", 16, 38, 25, 45, "Master Bedroom"),
]

LAYOUT_C = [  # 2-bed compact, kitchen at rear
    ("Car Porch",      "car_porch",      0,  0, 10, 12),
    ("Drawing Room",   "drawing_room",  10,  0, 25, 12),
    ("Lobby",          "lobby",          0, 12,  8, 22),
    ("TV Lounge",      "tv_lounge",      8, 12, 25, 22),
    ("Common Bath",    "bathroom",       0, 22,  8, 28),
    # Kitchen moved off the rear row (it was boxed in by bedrooms and only
    # reachable through one) to the east wall next to the TV lounge.
    ("Dining",         "dining",         8, 22, 17, 28),
    ("Kitchen",        "kitchen",       17, 22, 25, 28),
    ("Bedroom",        "bedroom",        0, 28, 12, 38),
    ("Master Bedroom", "master_bedroom",12, 28, 25, 40),
    ("Store",          "store",          0, 38, 12, 45),
    ("Master Bath",    "attached_bath", 12, 40, 25, 45, "Master Bedroom"),
]

LAYOUT_D = [  # 3-bed with servant quarter (on east rear)
    ("Car Porch",      "car_porch",      0,  0, 10, 12),
    ("Drawing Room",   "drawing_room",  10,  0, 25, 12),
    ("Lobby",          "lobby",          0, 12,  8, 22),
    ("Dining",         "dining",         8, 12, 16, 22),
    ("Kitchen",        "kitchen",       16, 12, 25, 22),
    ("Common Bath",    "bathroom",       0, 22,  8, 28),
    ("Store",          "store",          8, 22, 16, 28),
    ("TV Lounge",      "tv_lounge",     16, 22, 25, 28),
    ("Bedroom 1",      "bedroom",        0, 28, 10, 37),
    ("Master Bedroom", "master_bedroom",10, 28, 25, 38),
    ("Bedroom 2",      "bedroom",        0, 37, 10, 45),
    ("Servant Quarter","servant_quarter",10,38, 18, 45),
    ("Master Bath",    "attached_bath", 18, 38, 25, 45, "Master Bedroom"),
]

LAYOUT_E = [  # 3-bed with prayer room instead of store
    ("Car Porch",      "car_porch",      0,  0, 10, 12),
    ("Drawing Room",   "drawing_room",  10,  0, 25, 12),
    ("Lobby",          "lobby",          0, 12,  8, 22),
    ("Dining",         "dining",         8, 12, 16, 22),
    ("Kitchen",        "kitchen",       16, 12, 25, 22),
    ("Common Bath",    "bathroom",       0, 22,  8, 28),
    ("Prayer Room",    "prayer_room",    8, 22, 16, 28),
    ("TV Lounge",      "tv_lounge",     16, 22, 25, 28),
    ("Bedroom 1",      "bedroom",        0, 28, 12, 37),
    ("Master Bedroom", "master_bedroom",12, 28, 25, 40),
    ("Bedroom 2",      "bedroom",        0, 37, 12, 45),
    ("Master Bath",    "attached_bath", 12, 40, 25, 45, "Master Bedroom"),
]


# ---------- Spec list ----------
#   (lib_id_short, layout, facing, bedroom_count, bathroom_count, extras_note)

SPECS = [
    ("lib_01_s_3bed_east_kitchen",  LAYOUT_A, "S", 3, 2, "east-wall kitchen"),
    ("lib_02_s_3bed_sehan",         LAYOUT_B, "S", 3, 2, "with sehan courtyard"),
    ("lib_03_s_2bed_rear_kitchen",  LAYOUT_C, "S", 2, 2, "compact, kitchen at rear"),
    ("lib_04_n_3bed_east_kitchen",  LAYOUT_A, "N", 3, 2, "north-facing variant"),
    ("lib_05_n_3bed_sehan",         LAYOUT_B, "N", 3, 2, "north-facing with sehan"),
    ("lib_06_n_2bed_rear_kitchen",  LAYOUT_C, "N", 2, 2, "north-facing compact"),
    ("lib_07_e_3bed_east_kitchen",  LAYOUT_A, "E", 3, 2, "east-facing variant"),
    ("lib_08_e_3bed_sehan",         LAYOUT_B, "E", 3, 2, "east-facing with sehan"),
    ("lib_09_e_2bed_rear_kitchen",  LAYOUT_C, "E", 2, 2, "east-facing compact"),
    ("lib_10_w_3bed_east_kitchen",  LAYOUT_A, "W", 3, 2, "west-facing variant"),
    ("lib_11_w_3bed_sehan",         LAYOUT_B, "W", 3, 2, "west-facing with sehan"),
    ("lib_12_w_2bed_rear_kitchen",  LAYOUT_C, "W", 2, 2, "west-facing compact"),
    ("lib_13_s_3bed_servant",       LAYOUT_D, "S", 3, 2, "3-bed with servant quarter"),
    ("lib_14_s_3bed_prayer",        LAYOUT_E, "S", 3, 2, "3-bed with prayer room"),
    ("lib_15_e_3bed_servant",       LAYOUT_D, "E", 3, 2, "east-facing 3-bed with servant"),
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
