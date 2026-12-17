"""Prompt builders for designer, evaluator, and Phase-8 NL/explain/suggest.

Rooms-only output: the LLM returns a JSON list of axis-aligned
rectangles with a name and a RoomType.  Our code generates walls and
openings.  This is the single biggest lever for keeping LLM output
valid — see /docs/decisions.md Phase 4.
"""
from __future__ import annotations

import json
from typing import Any

from ..models.compliance import ComplianceReport, Finding
from ..models.plan import Brief, Plan, Plot
from ..models.rule import Rule

ROOM_TYPES = [
    "bedroom", "master_bedroom", "bathroom", "attached_bath",
    "kitchen", "drawing_room", "dining", "tv_lounge", "car_porch",
    "lawn", "store", "servant_quarter", "stair", "lobby", "laundry",
    "open_courtyard", "prayer_room", "other",
]


DESIGNER_SYSTEM = """You are a residential floor-plan designer for 5 marla
houses in Lahore, Pakistan (LDA jurisdiction). You draft the room layout
for the GROUND floor only.

Hard constraints:
 * The plot is an axis-aligned rectangle. Coordinates are decimal feet,
   origin at the front-left, +x to the right, +y away from the road.
 * Every room is an axis-aligned rectangle given as (x1, y1, x2, y2).
 * Rooms must be fully inside the plot: 0 <= x1 < x2 <= width, 0 <= y1 < y2 <= depth.
 * Rooms must NOT overlap each other.
 * No gaps are required; it is fine for rooms to fill the plot.
 * Do not output walls, doors or windows — our code generates those.

Output: a single JSON object matching:
  {"rooms": [
     {"name": "Bedroom 1", "type": "bedroom",
      "x1": 0, "y1": 28, "x2": 12, "y2": 37,
      "attached_to": null},
     ...
  ]}
Valid types: """ + ", ".join(ROOM_TYPES) + """.
`attached_to` is optional (null or the "name" string of another room) —
use it for an `attached_bath` room pointing at its bedroom.
Return ONLY the JSON object, no commentary, no code fences.
"""


def _brief_summary(brief: Brief) -> str:
    bits: list[str] = [f"{brief.bedrooms} bedrooms",
                       f"{brief.bathrooms} bathrooms",
                       f"attached_baths={brief.attached_baths}"]
    for flag, label in [
        ("needs_drawing_room", "drawing room"),
        ("needs_tv_lounge", "TV lounge"),
        ("needs_dining", "dining"),
        ("needs_car_porch", "car porch"),
        ("needs_servant_quarter", "servant quarter"),
        ("needs_store", "store"),
        ("needs_lawn", "lawn"),
        ("needs_sehan", "sehan (courtyard)"),
        ("needs_prayer_room", "prayer room"),
    ]:
        if getattr(brief, flag):
            bits.append(label)
    bits.append(f"kitchen_type={brief.kitchen_type}")
    if brief.special_notes:
        bits.append(f"notes: {brief.special_notes}")
    return "; ".join(bits)


def _plan_as_example(plan: Plan) -> dict:
    rooms = []
    name_by_id = {str(r.id): r.name for f in plan.floors for r in f.rooms}
    for f in plan.floors:
        for r in f.rooms:
            xs = [p.x for p in r.polygon.outer]
            ys = [p.y for p in r.polygon.outer]
            rooms.append({
                "name": r.name,
                "type": r.type.value,
                "x1": min(xs), "y1": min(ys),
                "x2": max(xs), "y2": max(ys),
                "attached_to": name_by_id.get(str(r.attached_to)) if r.attached_to else None,
            })
    return {"rooms": rooms}


def build_designer_prompt(
    brief: Brief,
    plot: Plot,
    examples: list[Plan],
    round_index: int,
    previous_failures: list[str] | None = None,
) -> list[dict[str, str]]:
    parts: list[str] = []
    parts.append(f"Brief: {_brief_summary(brief)}")
    if brief.raw_text:
        parts.append(f"Original brief text: {brief.raw_text!r}")
    parts.append(
        f"Plot: {plot.width_ft:.1f} ft x {plot.depth_ft:.1f} ft, "
        f"facing {plot.facing.value}. Road is at y=0."
    )
    parts.append(f"Round: {round_index}")
    if examples:
        parts.append("Here are similar validated layouts from our library "
                     "(JSON). Use them as inspiration, do not copy verbatim:")
        for i, ex in enumerate(examples, start=1):
            parts.append(f"Example {i}:\n{json.dumps(_plan_as_example(ex))}")
    if previous_failures:
        parts.append("Previous attempt failed these rules — fix them:")
        for m in previous_failures:
            parts.append(f"  - {m}")
    parts.append(
        "Now output the rooms JSON for this brief and plot. "
        "Rooms-only, no walls or doors."
    )
    return [
        {"role": "system", "content": DESIGNER_SYSTEM},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


# ---------- Phase 8: NL edit ----------

NL_EDIT_SYSTEM = """You are editing a residential floor plan for a 5 marla
house in Lahore, Pakistan (LDA jurisdiction). The user types an
instruction in English or Roman Urdu; you return either:

(A) a complete, updated rooms list reflecting the instruction, OR
(B) a clarifying question if the instruction is ambiguous — DO NOT guess.

Coordinates are decimal feet. Origin at the front-left of the plot,
+x to the right, +y away from the road (road is at y=0). The plot is
an axis-aligned rectangle; keep every room strictly inside it and do
not overlap other rooms.

Preserve each room's `id` string from the input when you keep or move
that room. Omit `id` only for brand-new rooms you add. You may change
a room's rectangle, type, name, or attached_to — but do not change its
id. You may delete a room by leaving it out.

Output ONE JSON object, no commentary, no code fences.

Form (A) — concrete edit:
  {"rooms": [
    {"id": "<echo>", "name": "Kitchen", "type": "kitchen",
     "x1": 0, "y1": 28, "x2": 12, "y2": 38, "attached_to": null},
    ...
  ]}

Form (B) — clarifying question:
  {"ask": "Which bedroom should the attached bath connect to — the one
   near the gate or the one at the back?"}

Use form (B) when:
  * The instruction names an object that does not exist uniquely in the
    plan ("the big room" with no clear referent).
  * The instruction could be satisfied in two very different ways.
  * The user asks for something that would require more than one room
    to be added or removed without clear guidance (e.g. "redesign the
    whole floor").

NEVER mix forms. Valid types: """ + ", ".join(ROOM_TYPES) + """.
"""


def _report_bullets(report: ComplianceReport | None, max_items: int = 10) -> str:
    if not report:
        return ""
    lines: list[str] = []
    fails = [f for f in (report.legal + report.recommendations)
             if f.status == "fail"][:max_items]
    for f in fails:
        prov = " [provisional]" if f.provisional else ""
        lines.append(
            f"  - [{f.kind}/{f.severity}] {f.rule_id}{prov}: {f.message}"
        )
    return "\n".join(lines)


def build_nl_edit_prompt(
    plot: Plot,
    rooms_spec: list[dict[str, Any]],
    instruction: str,
    report: ComplianceReport | None = None,
) -> list[dict[str, str]]:
    parts: list[str] = []
    parts.append(
        f"Plot: {plot.width_ft:.1f} ft x {plot.depth_ft:.1f} ft, "
        f"facing {plot.facing.value}. Road is at y=0."
    )
    parts.append("Current rooms (JSON):")
    parts.append(json.dumps({"rooms": rooms_spec}, ensure_ascii=False))
    bullets = _report_bullets(report)
    if bullets:
        parts.append("Current compliance issues (do not fix unless asked):")
        parts.append(bullets)
    parts.append(f"User instruction: {instruction!r}")
    parts.append(
        "Return ONE JSON object: either the complete new rooms list, or an "
        "`ask` field with a clarifying question. Do not return partial rooms."
    )
    return [
        {"role": "system", "content": NL_EDIT_SYSTEM},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


# ---------- Phase 8: Explain ----------

_LANGUAGE_INSTR = {
    "en": "Answer in plain English in 2-4 short sentences.",
    "ur": "Answer in Urdu (Nastaliq) in 2-4 short sentences. No English words except numeric units if needed.",
    "roman-ur": "Answer in Roman Urdu (Urdu written with English letters) in 2-4 short sentences.",
}

EXPLAIN_SYSTEM = """You explain one building-code finding to a non-technical
homeowner. Use ONLY the facts provided — do not invent clauses, numbers, or
new requirements. Do not claim the finding passes or fails: the engine has
already decided that. Your job is to explain WHY it matters and WHAT the
measured value is vs the limit. If the rule is flagged as `provisional: true`
note that the exact clause is still being verified.

Be concrete: name the room(s) or wall(s) mentioned in the finding, cite the
measured value and the limit, and finish with one line on how to fix it if
the finding has a `fix_hint`.

Never: invent a new number or clause, give legal advice, or recommend
ignoring the rule.
"""


def build_explain_prompt(
    finding: Finding,
    rule: Rule | None,
    language: str,
) -> list[dict[str, str]]:
    facts: dict[str, Any] = {
        "rule_id": finding.rule_id,
        "rule_title": finding.rule_title,
        "kind": finding.kind,
        "severity": finding.severity,
        "status": finding.status,
        "measured": finding.measured,
        "limit": finding.limit,
        "unit": finding.unit,
        "clause": finding.clause,
        "message": finding.message,
        "fix_hint": finding.fix_hint,
        "provisional": finding.provisional,
    }
    if rule is not None:
        facts["source_document"] = getattr(rule, "source_document", None)
        inote = getattr(rule, "interpretation_note", None)
        if inote:
            facts["interpretation_note"] = inote
    user = (
        "Facts (JSON):\n"
        + json.dumps(facts, ensure_ascii=False, indent=2)
        + "\n\n"
        + _LANGUAGE_INSTR.get(language, _LANGUAGE_INSTR["en"])
    )
    return [
        {"role": "system", "content": EXPLAIN_SYSTEM},
        {"role": "user", "content": user},
    ]


# ---------- Phase 8: Suggest fixes ----------

SUGGEST_SYSTEM = """You propose edits that fix ONE specific floor-plan
compliance finding. You will receive the plot, the current rooms list
(with ids), and the finding to fix.

Output ONE JSON object:

  {"proposals": [
    {"label": "Widen kitchen to 10 ft",
     "rooms": [ ...complete rooms list reflecting the edit, same schema
                as the NL-edit tool, preserving ids... ]},
    ...  (up to 3 proposals)
  ]}

Hard constraints (same as NL edit):
  * Every room is an axis-aligned rectangle inside the plot.
  * Rooms do not overlap.
  * Preserve each existing room's `id` when you keep or move it.
  * Do NOT change rooms that are unrelated to the fix.
  * Do NOT invent new rule values — base your edit on the finding's
    `limit` and `measured` fields.

Return ONLY the JSON object, no commentary, no fences. Proposals that
would break other legal rules will be filtered by our engine, so be
conservative — a small, targeted edit is better than a full redesign.
Valid room types: """ + ", ".join(ROOM_TYPES) + """.
"""


def build_suggest_prompt(
    plot: Plot,
    rooms_spec: list[dict[str, Any]],
    finding: Finding,
    rule: Rule | None,
) -> list[dict[str, str]]:
    parts: list[str] = []
    parts.append(
        f"Plot: {plot.width_ft:.1f} ft x {plot.depth_ft:.1f} ft, "
        f"facing {plot.facing.value}."
    )
    parts.append("Current rooms (JSON):")
    parts.append(json.dumps({"rooms": rooms_spec}, ensure_ascii=False))
    finding_facts = {
        "rule_id": finding.rule_id,
        "rule_title": finding.rule_title,
        "kind": finding.kind,
        "severity": finding.severity,
        "measured": finding.measured,
        "limit": finding.limit,
        "unit": finding.unit,
        "message": finding.message,
        "fix_hint": finding.fix_hint,
        "affected": finding.affected,
        "provisional": finding.provisional,
    }
    if rule is not None:
        inote = getattr(rule, "interpretation_note", None)
        if inote:
            finding_facts["interpretation_note"] = inote
    parts.append("Finding to fix (JSON):")
    parts.append(json.dumps(finding_facts, ensure_ascii=False))
    parts.append(
        "Propose up to 3 small edits that would make this specific finding "
        "pass, as `{proposals: [...]}` per the system instructions."
    )
    return [
        {"role": "system", "content": SUGGEST_SYSTEM},
        {"role": "user", "content": "\n\n".join(parts)},
    ]
