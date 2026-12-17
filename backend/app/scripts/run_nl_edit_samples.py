"""Run 10 NL-edit sample instructions against the engine with a MockLLM.

Each sample pairs a plain-language instruction with a hand-crafted mock
response (so the test is deterministic). We then call `apply_nl_edit`
and record whether the result was an edit / clarify / error, with the
diff summary. The script prints a Markdown-friendly report; we paste
its output into /docs/nl_edit_examples.md.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.scripts.run_nl_edit_samples
"""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

from app.ai.llm import MockLLM
from app.ai.nl_edit import apply_nl_edit
from app.engine import check_plan
from app.library.retrieval import load_library


def _rooms_spec(plan) -> list[dict[str, Any]]:
    name_by_id = {str(r.id): r.name for f in plan.floors for r in f.rooms}
    out = []
    for f in plan.floors:
        for r in f.rooms:
            xs = [p.x for p in r.polygon.outer]
            ys = [p.y for p in r.polygon.outer]
            out.append({
                "id": str(r.id),
                "name": r.name,
                "type": r.type.value,
                "x1": min(xs), "y1": min(ys),
                "x2": max(xs), "y2": max(ys),
                "attached_to": (name_by_id.get(str(r.attached_to))
                                if r.attached_to else None),
            })
    return out


def _mutate(spec: list[dict[str, Any]], **named_updates) -> list[dict[str, Any]]:
    """Return a deep-copied rooms spec with per-room rect fields overridden.

    `named_updates` is name -> dict of x1/y1/x2/y2/type/name fields to merge.
    """
    out = deepcopy(spec)
    for r in out:
        if r["name"] in named_updates:
            r.update(named_updates[r["name"]])
    return out


def _add(spec, **room):
    out = deepcopy(spec)
    out.append(room)
    return out


def main() -> None:  # noqa: PLR0915
    plan = load_library()[0].plan
    spec = _rooms_spec(plan)
    report = check_plan(plan)

    # Each case: (instruction, canned_responses_for_the_llm, note)
    cases: list[tuple[str, list[str], str]] = []

    # 1. Widen kitchen
    cases.append((
        "make the kitchen bigger",
        [json.dumps({"rooms": _mutate(spec,
            Kitchen={"x1": 14.0},
            Dining={"x2": 14.0},
        )})],
        "Kitchen gains 2 ft to the left; Dining loses 2 ft on the right.",
    ))

    # 2. Rename a room
    cases.append((
        "rename Bedroom 1 to Kids Room",
        [json.dumps({"rooms": _mutate(spec,
            **{"Bedroom 1": {"name": "Kids Room"}},
        )})],
        "Name only — walls unchanged.",
    ))

    # 3. Change room type
    cases.append((
        "turn the store into a prayer room",
        [json.dumps({"rooms": _mutate(spec,
            Store={"type": "prayer_room", "name": "Prayer Room"},
        )})],
        "Type + name swap.",
    ))

    # 4. Shrink master bath
    cases.append((
        "make the master bath a bit smaller",
        [json.dumps({"rooms": _mutate(spec,
            **{"Master Bath": {"x1": 15.0}},
            **{"Master Bedroom": {"x2": 15.0}},
        )})],
        "Bath shrinks by 3 ft; master bedroom grows by 3 ft to keep geometry consistent.",
    ))

    # 5. Add a store under the stairs (we don't have stairs here, so add a 4x5 store)
    new_store = {
        "name": "Under-stair Store", "type": "store",
        "x1": 0.0, "y1": 22.0, "x2": 4.0, "y2": 25.0,
    }
    # Shrink Common Bath so it does not overlap the new store.
    cases.append((
        "add a store under the stairs",
        [json.dumps({"rooms": _add(_mutate(spec,
            **{"Common Bath": {"x1": 4.0}}), **new_store)})],
        "Common Bath shortens on the left; new 4 x 3 ft store occupies the freed corner.",
    ))

    # 6. Roman Urdu — move kitchen away from lounge
    cases.append((
        "kitchen ko lounge se door karo",
        [json.dumps({"rooms": _mutate(spec,
            Kitchen={"x1": 18.0, "x2": 25.0, "y1": 12.0, "y2": 18.0},
            Dining={"x1": 8.0, "x2": 18.0, "y1": 12.0, "y2": 22.0},
            **{"TV Lounge": {"y1": 18.0}},
        )})],
        "Kitchen pulled north-east, Dining and TV Lounge adjust.",
    ))

    # 7. Ambiguous — multiple bedrooms
    cases.append((
        "make the bedroom bigger",
        [json.dumps({
            "ask": "There are two bedrooms plus a master bedroom. "
                   "Which one should I enlarge?",
        })],
        "Ambiguous: more than one bedroom. Model asks instead of guessing.",
    ))

    # 8. Over-plot — invalid; expect error after 2 attempts
    broken = _mutate(spec, Kitchen={"y2": 999})
    cases.append((
        "make the kitchen huge",
        [json.dumps({"rooms": broken}),
         json.dumps({"rooms": broken})],
        "LLM returns rooms outside the plot; engine rejects both attempts; graceful error.",
    ))

    # 9. Swap drawing room and car porch (facing the gate)
    cases.append((
        "move drawing room next to the gate",
        [json.dumps({"rooms": _mutate(spec,
            **{"Drawing Room": {"x1": 0.0, "x2": 15.0, "y1": 0.0, "y2": 12.0}},
            **{"Car Porch": {"x1": 15.0, "x2": 25.0, "y1": 0.0, "y2": 12.0}},
        )})],
        "Drawing room moved to the left (gate side); car porch moved right.",
    ))

    # 10. Delete a room
    cases.append((
        "remove the dining room, I'll eat in the TV lounge",
        [json.dumps({"rooms": [r for r in spec if r["name"] != "Dining"]
                     + [  # expand TV lounge into the freed area
                         {**r,
                          "x1": 8.0 if r["name"] == "TV Lounge" else r["x1"]}
                         if r["name"] == "TV Lounge" else r
                         for r in spec if r["name"] == "TV Lounge"
                     ]})],
        "Dining removed; TV Lounge expanded left to cover the gap.",
    ))

    print("# NL-edit samples — results\n")
    print("Run on the library's first plan "
          "(5 marla, S-facing, 25 x 45 ft). The LLM is scripted with a "
          "canned response per case so the result is deterministic.\n")
    print("| # | Instruction | Outcome | Modified | Added | Removed | Legal after |")
    print("|---|---|---|---|---|---|---|")
    for i, (instruction, canned, note) in enumerate(cases, start=1):
        mock = MockLLM(canned=list(canned))
        try:
            result = apply_nl_edit(plan, instruction, report, mock)
        except Exception as e:
            print(f"| {i} | {instruction!r} | exception | — | — | — | — |")
            print(f"\n**Case {i}** — {instruction!r}: _{note}_\n")
            print(f"- exception: `{e}`\n")
            continue
        if result.plan is not None and result.diff is not None and result.report is not None:
            outcome = "edit"
            mod = len(result.diff.modified_ids)
            add = len(result.diff.added_ids)
            rem = len(result.diff.removed_ids)
            legal_after = result.report.legal_summary.failed
        elif result.clarifying_question:
            outcome = "clarify"
            mod = add = rem = 0
            legal_after = "n/a"
        else:
            outcome = "error"
            mod = add = rem = 0
            legal_after = "n/a"
        print(f"| {i} | {instruction!r} | {outcome} | {mod} | {add} | {rem} | {legal_after} |")
        print(f"\n**Case {i}** — {instruction!r}: _{note}_\n")
        if outcome == "edit":
            diff = result.diff
            assert diff is not None
            for rd in diff.rooms:
                if rd.change == "unchanged":
                    continue
                if rd.change == "modified":
                    b = rd.before
                    a = rd.after
                    if b and a:
                        bw, bh = b["x2"] - b["x1"], b["y2"] - b["y1"]
                        aw, ah = a["x2"] - a["x1"], a["y2"] - a["y1"]
                        print(f"  - ~ {rd.name}: "
                              f"{bw:.1f}x{bh:.1f} -> {aw:.1f}x{ah:.1f} ft")
                elif rd.change == "added":
                    a = rd.after
                    if a:
                        aw, ah = a["x2"] - a["x1"], a["y2"] - a["y1"]
                        print(f"  - + {rd.name} ({a['type']}) "
                              f"{aw:.1f}x{ah:.1f} ft at ({a['x1']:.1f},{a['y1']:.1f})")
                elif rd.change == "removed":
                    print(f"  - - {rd.name}")
            assert result.report is not None
            print(f"  - legal after: {result.report.legal_summary.failed} failing, "
                  f"{result.report.recommendations_summary.failed} advice")
        elif outcome == "clarify":
            print(f"  - asked: _{result.clarifying_question}_")
        else:
            print(f"  - error: `{result.error}`")
        print()


if __name__ == "__main__":
    main()
