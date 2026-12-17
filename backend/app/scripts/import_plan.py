"""Import a Plan JSON a team member drew: validate, normalise ids, save.

Does:
  1. Load the JSON and validate it against the Plan schema (loud errors).
  2. Reassign a fresh deterministic `plan_id` and fresh room UUIDs so the
     import cannot clash with existing library ids.
  3. Mark the provenance (`meta.created_by = library`, extras add the
     original filename).
  4. Write the normalised plan to plan_library/<name>.json.

Usage:
    python -m app.scripts.import_plan path/to/their_plan.json [--name lib_16_foo]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from ..engine import check_plan
from ..library.retrieval import DEFAULT_LIBRARY_DIR
from ..models.plan import Plan

HARD_RULES = {"lda.rooms_do_not_overlap", "lda.rooms_inside_plot_5marla"}


def _slug(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")
    return s or "imported"


def _uuid(name: str, kind: str, index: int = 0) -> str:
    return str(uuid5(NAMESPACE_URL, f"naqsha-library|{name}|{kind}|{index}"))


def normalise(raw: dict, target_name: str, source_filename: str) -> Plan:
    """Validate raw dict against Plan, then re-stamp ids under target_name."""
    plan = Plan.model_validate(raw)

    # Rebuild rooms with fresh ids, keeping attached_to pointing to the
    # new (post-import) room id of the referenced room.
    old_to_new: dict = {}
    new_floors = []
    for floor in plan.floors:
        new_rooms = []
        for i, r in enumerate(floor.rooms):
            new_id = _uuid(target_name, "room", i + 100 * floor.index)
            old_to_new[r.id] = new_id
            new_rooms.append(r.model_copy(update={"id": new_id}))
        new_floors.append(floor.model_copy(update={"rooms": new_rooms}))

    # Second pass: fix attached_to references.
    for floor in new_floors:
        for r in floor.rooms:
            if r.attached_to and r.attached_to in old_to_new:
                new_ref = old_to_new[r.attached_to]
                r.attached_to = new_ref  # mutate (Pydantic v2 allows)

    # Fresh plan_id, mark provenance.
    new_meta = plan.meta.model_copy(update={
        "plan_id": _uuid(target_name, "plan"),
        "version": 1,
        "created_by": "library",
        "brief": plan.meta.brief.model_copy(update={
            "extras": {
                **plan.meta.brief.extras,
                "source": "team-drawn synthetic examples",
                "imported_from": source_filename,
            }
        }),
    })

    # Walls and openings are coupled to old ids; drop so the caller
    # regenerates on next use.
    return plan.model_copy(update={
        "meta": new_meta,
        "floors": new_floors,
        "walls": [],
        "openings": [],
    })


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path, help="path to the team member's Plan JSON")
    ap.add_argument("--name", default=None,
                    help="target name under plan_library/ (without .json). "
                         "Default: slug of the source filename.")
    ap.add_argument("--library-dir", type=Path, default=DEFAULT_LIBRARY_DIR)
    ap.add_argument("--force", action="store_true",
                    help="overwrite an existing target file")
    args = ap.parse_args()

    raw = json.loads(args.source.read_text(encoding="utf-8"))
    target = args.name or _slug(args.source.stem)
    plan = normalise(raw, target_name=target, source_filename=args.source.name)

    # Run the hard-rule subset of the checker before saving.
    report = check_plan(plan)
    hard_fail = [
        f for f in report.legal
        if f.status == "fail" and f.rule_id in HARD_RULES
    ]
    if hard_fail:
        print("Refusing to import — hard geometry rules broken:")
        for f in hard_fail:
            print(f"  - {f.rule_id}: {f.message}")
        return 1

    out = args.library_dir / f"{target}.json"
    if out.exists() and not args.force:
        print(f"{out} already exists. Re-run with --force to overwrite.")
        return 1
    args.library_dir.mkdir(parents=True, exist_ok=True)
    out.write_text(plan.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Imported -> {out}")
    print(f"  rooms: {sum(len(f.rooms) for f in plan.floors)}, "
          f"plot: {plan.plot.width_ft:.0f}x{plan.plot.depth_ft:.0f} ft "
          f"({plan.plot.facing.value}-facing)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
