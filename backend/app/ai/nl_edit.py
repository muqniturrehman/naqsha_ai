"""Natural-language editing + explain + suggest-fixes.

All three take a current Plan and talk to the LLM but NEVER let it decide
compliance:
  * `apply_nl_edit` returns a candidate plan (schema-validated) which the
    caller shows to the user and the user accepts; the rule engine runs
    on that candidate exactly like any other plan.
  * `explain_finding` produces plain-English text grounded in the rule's
    YAML fields and measured values — it cannot flip pass/fail and always
    repeats the "provisional" warning when `rule.verified == False`.
  * `suggest_fixes` has the LLM propose up to 3 edits; each proposal is
    verified by actually running `check_plan`; only proposals that both
    (a) flip the targeted finding to `pass` and (b) do NOT introduce a
    new failing bylaw-error are returned.

Tokens are bounded per request to keep cost predictable and to stop a
runaway prompt from consuming the quota.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError

from ..engine import check_plan
from ..geometry.openings import place_default_openings
from ..geometry.walls import regenerate_walls
from ..models.compliance import ComplianceReport, Finding
from ..models.plan import Plan, Point, Polygon, Room, RoomType
from ..models.rule import Rule
from ..rules.loader import load_rules
from .brief import _extract_json
from .llm import LLM, LLMResponse
from .prompts import (
    build_explain_prompt,
    build_nl_edit_prompt,
    build_suggest_prompt,
)

logger = logging.getLogger(__name__)

# Keep requests bounded (CLAUDE.md: cap tokens per request).
MAX_INSTRUCTION_CHARS = 1000
MAX_TOKENS_NL_EDIT = 2048
MAX_TOKENS_EXPLAIN = 400
MAX_TOKENS_SUGGEST = 2048
MAX_SUGGESTIONS = 3


# ---------- Diff ----------

@dataclass
class RoomDiff:
    """What changed between the before-plan and the after-plan for one room."""
    id: str
    name: str
    change: str                                    # "added" | "removed" | "modified" | "unchanged"
    before: dict[str, Any] | None = None           # {x1,y1,x2,y2,type,name}
    after: dict[str, Any] | None = None


@dataclass
class PlanDiff:
    """Summary of what the proposed plan changes from the current plan."""
    rooms: list[RoomDiff] = field(default_factory=list)
    added_ids: list[str] = field(default_factory=list)
    removed_ids: list[str] = field(default_factory=list)
    modified_ids: list[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not (self.added_ids or self.removed_ids or self.modified_ids)


def _room_summary(room: Room) -> dict[str, Any]:
    xs = [p.x for p in room.polygon.outer]
    ys = [p.y for p in room.polygon.outer]
    return {
        "name": room.name,
        "type": room.type.value,
        "x1": round(min(xs), 3),
        "y1": round(min(ys), 3),
        "x2": round(max(xs), 3),
        "y2": round(max(ys), 3),
    }


def _rooms_by_id(plan: Plan) -> dict[str, Room]:
    out: dict[str, Room] = {}
    for f in plan.floors:
        for r in f.rooms:
            out[str(r.id)] = r
    return out


def diff_plans(before: Plan, after: Plan) -> PlanDiff:
    b = _rooms_by_id(before)
    a = _rooms_by_id(after)
    diff = PlanDiff()
    for rid, room in b.items():
        if rid not in a:
            diff.rooms.append(RoomDiff(
                id=rid, name=room.name, change="removed",
                before=_room_summary(room), after=None,
            ))
            diff.removed_ids.append(rid)
    for rid, room in a.items():
        if rid not in b:
            diff.rooms.append(RoomDiff(
                id=rid, name=room.name, change="added",
                before=None, after=_room_summary(room),
            ))
            diff.added_ids.append(rid)
            continue
        b_sum = _room_summary(b[rid])
        a_sum = _room_summary(room)
        if b_sum != a_sum:
            diff.rooms.append(RoomDiff(
                id=rid, name=room.name, change="modified",
                before=b_sum, after=a_sum,
            ))
            diff.modified_ids.append(rid)
        else:
            diff.rooms.append(RoomDiff(
                id=rid, name=room.name, change="unchanged",
                before=b_sum, after=a_sum,
            ))
    return diff


# ---------- NL edit ----------

@dataclass
class NLEditResult:
    """Outcome of an NL edit request.

    One of three states:
      * `plan is None and clarifying_question is not None`: the model
        refused to guess and asked a follow-up question.
      * `plan is not None and clarifying_question is None`: the model
        produced a candidate plan. `diff` describes the change against
        the input plan; `report` is the rule-engine result on the
        candidate.
      * `error is not None`: validation failed. (The caller should show
        a plain error and keep the current plan.)
    """
    plan: Plan | None
    diff: PlanDiff | None
    report: ComplianceReport | None
    clarifying_question: str | None
    llm: LLMResponse
    error: str | None = None


def _plan_to_rooms_spec(plan: Plan) -> list[dict[str, Any]]:
    """Serialise the plan's rooms as the rooms-only JSON the LLM speaks."""
    name_by_id = {str(r.id): r.name for f in plan.floors for r in f.rooms}
    rooms: list[dict[str, Any]] = []
    for f in plan.floors:
        for r in f.rooms:
            xs = [p.x for p in r.polygon.outer]
            ys = [p.y for p in r.polygon.outer]
            rooms.append({
                "id": str(r.id),
                "name": r.name,
                "type": r.type.value,
                "x1": round(min(xs), 3),
                "y1": round(min(ys), 3),
                "x2": round(max(xs), 3),
                "y2": round(max(ys), 3),
                "attached_to": (name_by_id.get(str(r.attached_to))
                                if r.attached_to else None),
            })
    return rooms


def _rooms_from_spec(
    rooms_spec: list[dict[str, Any]],
    base: Plan,
) -> list[Room]:
    """Rebuild Room objects, preserving ids where the LLM echoed them back."""
    if not isinstance(rooms_spec, list) or not rooms_spec:
        raise ValueError("rooms list is empty or not a list")
    plot = base.plot
    name_to_id: dict[str, UUID] = {}
    existing_ids = {str(r.id) for f in base.floors for r in f.rooms}
    out: list[Room] = []
    for i, rs in enumerate(rooms_spec):
        name = rs.get("name") or f"Room {i + 1}"
        rtype_raw = rs.get("type")
        try:
            rtype = RoomType(rtype_raw)
        except ValueError as e:
            raise ValueError(
                f"room #{i+1} '{name}': unknown type {rtype_raw!r}"
            ) from e
        try:
            x1, y1 = float(rs["x1"]), float(rs["y1"])
            x2, y2 = float(rs["x2"]), float(rs["y2"])
        except (KeyError, TypeError, ValueError) as e:
            raise ValueError(
                f"room #{i+1} '{name}': missing/bad coordinates"
            ) from e
        if not (x1 < x2 and y1 < y2):
            raise ValueError(
                f"room #{i+1} '{name}': non-positive extent "
                f"{x1},{y1}->{x2},{y2}"
            )
        if (x1 < -1e-6 or y1 < -1e-6
                or x2 > plot.width_ft + 1e-6
                or y2 > plot.depth_ft + 1e-6):
            raise ValueError(
                f"room #{i+1} '{name}' is outside the plot "
                f"({x1},{y1})-({x2},{y2}) vs plot "
                f"{plot.width_ft}x{plot.depth_ft}"
            )
        raw_id = rs.get("id")
        if raw_id and str(raw_id) in existing_ids:
            rid = UUID(str(raw_id))
        else:
            rid = uuid4()
        name_to_id[name] = rid
        out.append(Room(
            id=rid, type=rtype, name=name,
            polygon=Polygon(outer=[
                Point(x=x1, y=y1), Point(x=x2, y=y1),
                Point(x=x2, y=y2), Point(x=x1, y=y2),
            ]),
        ))
    # Resolve attached_to by name (the designer prompt asks for names).
    for r, rs in zip(out, rooms_spec, strict=True):
        tgt = rs.get("attached_to")
        if tgt:
            if tgt not in name_to_id:
                raise ValueError(
                    f"room '{r.name}' attached_to unknown room {tgt!r}"
                )
            r.attached_to = name_to_id[tgt]
    return out


def _assemble_edited_plan(rooms: list[Room], base: Plan) -> Plan:
    """Rebuild a Plan with new rooms; walls + openings regenerate deterministically."""
    plan = base.model_copy(deep=True)
    # Replace the ground floor's rooms; multi-floor edits are out of scope here.
    if not plan.floors:
        raise ValueError("base plan has no floors")
    plan.floors[0].rooms = rooms
    plan.walls = regenerate_walls(plan)
    plan.openings = place_default_openings(plan)
    return plan


def apply_nl_edit(
    plan: Plan,
    instruction: str,
    report: ComplianceReport | None,
    llm: LLM,
) -> NLEditResult:
    """Ask the LLM for an edited plan OR a clarifying question.

    Guardrails:
      * Instruction length is bounded (CLAUDE.md token cap).
      * The LLM either returns rooms JSON or an `"ask"` field with a
        question — never a plan that partially changed outside the
        rooms list.
      * If schema validation fails, we retry ONCE with the error
        appended (same self-repair pattern the designer uses).
      * We never silently patch output; a second failure returns
        `error` and leaves the caller to show a plain message.
    """
    instruction = (instruction or "").strip()
    if not instruction:
        raise ValueError("empty instruction")
    if len(instruction) > MAX_INSTRUCTION_CHARS:
        raise ValueError(
            f"instruction too long ({len(instruction)} > "
            f"{MAX_INSTRUCTION_CHARS} chars)"
        )

    rooms_spec = _plan_to_rooms_spec(plan)
    messages = build_nl_edit_prompt(plan.plot, rooms_spec, instruction, report)

    last_err: str | None = None
    llm_resp: LLMResponse | None = None
    for attempt in range(2):
        if last_err:
            messages = messages + [{
                "role": "user",
                "content": (
                    f"Your previous response failed validation: {last_err}\n"
                    "Return ONLY a corrected JSON object with either `rooms` "
                    "or `ask`."
                ),
            }]
        llm_resp = llm.complete(
            messages,
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=MAX_TOKENS_NL_EDIT,
        )
        try:
            data = _extract_json(llm_resp.text)
        except ValueError as e:
            last_err = f"could not find JSON object: {e}"
            continue

        # Clarifying-question path: model may return {"ask": "..."} or
        # {"needs_clarification": true, "question": "..."}.
        question = _extract_clarifying_question(data)
        if question:
            logger.info("NL edit asked clarifying question: %s", question[:160])
            return NLEditResult(
                plan=None, diff=None, report=None,
                clarifying_question=question, llm=llm_resp,
            )

        # Rooms path.
        try:
            rooms = _rooms_from_spec(data.get("rooms", []), base=plan)
            edited = _assemble_edited_plan(rooms, base=plan)
            diff = diff_plans(plan, edited)
            edited_report = check_plan(edited)
            return NLEditResult(
                plan=edited, diff=diff, report=edited_report,
                clarifying_question=None, llm=llm_resp,
            )
        except (ValueError, ValidationError) as e:
            last_err = str(e)[:400]
            logger.warning("NL-edit attempt %d failed: %s", attempt + 1, last_err)

    # Both attempts failed.  Do not silently patch.
    assert llm_resp is not None  # at least one iteration ran
    return NLEditResult(
        plan=None, diff=None, report=None,
        clarifying_question=None,
        llm=llm_resp,
        error=f"LLM output failed validation twice: {last_err}",
    )


def _extract_clarifying_question(data: dict[str, Any]) -> str | None:
    if not isinstance(data, dict):
        return None
    if "rooms" in data and isinstance(data["rooms"], list) and data["rooms"]:
        # Rooms take precedence — "rooms" + "ask" together is ambiguous
        # and we prefer the concrete answer.
        return None
    for k in ("ask", "question", "clarifying_question"):
        v = data.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    if data.get("needs_clarification"):
        for k in ("message", "text"):
            v = data.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
    return None


# ---------- Explain ----------

@dataclass
class Explanation:
    text: str
    language: str
    llm: LLMResponse


def explain_finding(
    finding: Finding,
    rule: Rule | None,
    llm: LLM,
    language: str = "en",
) -> Explanation:
    """Explain a single finding in plain language.

    The prompt restricts the LLM to the finding's own facts (rule id,
    title, clause, measured value, limit, fix hint, provisional flag).
    The returned text is wrapped so that:
      * It never starts with "This rule passes/fails" — pass/fail is
        the engine's call; the explanation only summarises.
      * Provisional rules get a `(Provisional — clause not yet verified)`
        suffix, enforced by us even if the model forgets.
    """
    if language not in {"en", "ur", "roman-ur"}:
        language = "en"

    messages = build_explain_prompt(finding, rule, language)
    resp = llm.complete(
        messages,
        temperature=0.2,
        max_tokens=MAX_TOKENS_EXPLAIN,
    )
    text = (resp.text or "").strip()

    # Belt-and-braces: always append the provisional notice if the
    # finding is provisional, even if the LLM left it out.
    if finding.provisional:
        if "provisional" not in text.lower() and "عارضی" not in text:
            if language == "ur":
                text += "\n\n(عارضی: متعلقہ شق کی تصدیق باقی ہے۔)"
            elif language == "roman-ur":
                text += "\n\n(Provisional: is rule ki clause tasdeeq honi baaqi hai.)"
            else:
                text += "\n\n(Provisional — this rule's clause has not yet been verified.)"

    return Explanation(text=text, language=language, llm=resp)


# ---------- Suggest fixes ----------

@dataclass
class FixSuggestion:
    """A verified proposal for fixing one finding."""
    label: str                                     # one-line summary from the LLM
    plan: Plan
    diff: PlanDiff
    report: ComplianceReport
    fixes_target: bool                             # finding now passes
    introduces_new_legal_failure: bool             # a bylaw-error newly fails


@dataclass
class SuggestResult:
    suggestions: list[FixSuggestion]
    llm: LLMResponse
    raw_proposals: int                             # count returned before filtering


def suggest_fixes(
    plan: Plan,
    finding: Finding,
    llm: LLM,
) -> SuggestResult:
    """Ask the LLM for up to 3 edits that fix a finding; verify each.

    Verification:
      1. Re-run the rule engine on the proposed plan.
      2. Keep a proposal only if the exact rule (`finding.rule_id`)
         flips to `pass`, AND no verified bylaw-error rule that was
         passing in the input now fails.
    """
    rules = {r.id: r for r in load_rules()}
    rule = rules.get(finding.rule_id)
    messages = build_suggest_prompt(plan.plot, _plan_to_rooms_spec(plan),
                                    finding, rule)
    resp = llm.complete(
        messages,
        response_format={"type": "json_object"},
        temperature=0.3,
        max_tokens=MAX_TOKENS_SUGGEST,
    )
    try:
        data = _extract_json(resp.text)
    except ValueError as e:
        logger.warning("suggest_fixes: no JSON in response: %s", e)
        return SuggestResult(suggestions=[], llm=resp, raw_proposals=0)

    raw_props = data.get("proposals", [])
    if not isinstance(raw_props, list):
        return SuggestResult(suggestions=[], llm=resp, raw_proposals=0)

    before_report = check_plan(plan)
    before_failing_legal_ids = {
        f.rule_id for f in before_report.legal
        if f.status == "fail" and f.severity == "error" and not f.provisional
    }

    kept: list[FixSuggestion] = []
    for prop in raw_props[: MAX_SUGGESTIONS * 2]:
        if len(kept) >= MAX_SUGGESTIONS:
            break
        if not isinstance(prop, dict):
            continue
        label = str(prop.get("label", "Edit")).strip()[:120]
        rooms_spec = prop.get("rooms")
        if not isinstance(rooms_spec, list):
            continue
        try:
            rooms = _rooms_from_spec(rooms_spec, base=plan)
            edited = _assemble_edited_plan(rooms, base=plan)
        except (ValueError, ValidationError) as e:
            logger.info("suggest_fixes: discarded proposal: %s", e)
            continue
        after_report = check_plan(edited)
        target_findings = [f for f in (after_report.legal + after_report.recommendations)
                           if f.rule_id == finding.rule_id]
        fixes_target = any(f.status == "pass" for f in target_findings)
        after_failing_legal_ids = {
            f.rule_id for f in after_report.legal
            if f.status == "fail" and f.severity == "error" and not f.provisional
        }
        introduces_new_legal_failure = bool(
            after_failing_legal_ids - before_failing_legal_ids
        )
        if not fixes_target:
            logger.info("suggest_fixes: discarded — does not fix %s", finding.rule_id)
            continue
        if introduces_new_legal_failure:
            logger.info("suggest_fixes: discarded — breaks a legal rule")
            continue
        kept.append(FixSuggestion(
            label=label or "Edit",
            plan=edited,
            diff=diff_plans(plan, edited),
            report=after_report,
            fixes_target=fixes_target,
            introduces_new_legal_failure=introduces_new_legal_failure,
        ))

    return SuggestResult(
        suggestions=kept, llm=resp,
        raw_proposals=len(raw_props),
    )


__all__ = [
    "NLEditResult", "PlanDiff", "RoomDiff",
    "apply_nl_edit", "diff_plans",
    "Explanation", "explain_finding",
    "FixSuggestion", "SuggestResult", "suggest_fixes",
    "MAX_INSTRUCTION_CHARS",
]
