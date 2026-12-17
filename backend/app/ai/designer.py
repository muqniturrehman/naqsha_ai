"""Designer node: LLM-proposed rooms -> validated Plan.

The LLM returns a rooms-only JSON blob (see prompts.DESIGNER_SYSTEM).
This module:
  1. Calls the LLM.
  2. Parses and schema-validates the rooms.
  3. Builds a full Plan (regenerates walls, places default openings).
  4. On schema failure, retries ONCE with the error message appended.
  5. Returns (plan, llm_response) or raises DesignerError.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from uuid import UUID, uuid4

from pydantic import ValidationError

from ..geometry.openings import place_default_openings
from ..geometry.walls import regenerate_walls
from ..models.plan import (
    Brief,
    Facing,
    Floor,
    Meta,
    Plan,
    Plot,
    Point,
    Polygon,
    Room,
    RoomType,
)
from .brief import _extract_json
from .llm import LLM, LLMResponse
from .prompts import build_designer_prompt

logger = logging.getLogger(__name__)


class DesignerError(RuntimeError):
    pass


@dataclass
class DesignerResult:
    plan: Plan
    llm: LLMResponse
    retries: int


def _rooms_from_spec(rooms_spec: list[dict], plot: Plot) -> list[Room]:
    if not isinstance(rooms_spec, list) or not rooms_spec:
        raise ValueError("rooms list is empty or not a list")
    name_to_id: dict[str, UUID] = {}
    out: list[Room] = []
    for i, rs in enumerate(rooms_spec):
        name = rs.get("name") or f"Room {i + 1}"
        rtype_raw = rs.get("type")
        try:
            rtype = RoomType(rtype_raw)
        except ValueError as e:
            raise ValueError(f"room #{i+1} '{name}': unknown type {rtype_raw!r}") from e
        try:
            x1, y1 = float(rs["x1"]), float(rs["y1"])
            x2, y2 = float(rs["x2"]), float(rs["y2"])
        except (KeyError, TypeError, ValueError) as e:
            raise ValueError(f"room #{i+1} '{name}': missing/bad coordinates") from e
        if not (x1 < x2 and y1 < y2):
            raise ValueError(f"room #{i+1} '{name}': non-positive extent {x1},{y1}->{x2},{y2}")
        if x1 < -1e-6 or y1 < -1e-6 or x2 > plot.width_ft + 1e-6 or y2 > plot.depth_ft + 1e-6:
            raise ValueError(
                f"room #{i+1} '{name}' is outside the plot "
                f"({x1},{y1})-({x2},{y2}) vs plot {plot.width_ft}x{plot.depth_ft}"
            )
        rid = uuid4()
        name_to_id[name] = rid
        out.append(Room(
            id=rid, type=rtype, name=name,
            polygon=Polygon(outer=[
                Point(x=x1, y=y1), Point(x=x2, y=y1),
                Point(x=x2, y=y2), Point(x=x1, y=y2),
            ]),
        ))
    # Resolve attached_to by name.
    for r, rs in zip(out, rooms_spec, strict=True):
        tgt = rs.get("attached_to")
        if tgt:
            if tgt not in name_to_id:
                raise ValueError(f"room '{r.name}' attached_to unknown room {tgt!r}")
            r.attached_to = name_to_id[tgt]
    return out


def _assemble_plan(rooms: list[Room], brief: Brief, plot: Plot) -> Plan:
    plan = Plan(
        meta=Meta(plan_id=uuid4(), brief=brief, note="Pre-design aid — not an approved drawing."),
        plot=plot,
        floors=[Floor(index=0, rooms=rooms, stairs=[])],
    )
    plan.walls = regenerate_walls(plan)
    plan.openings = place_default_openings(plan)
    return plan


def design_once(
    brief: Brief,
    plot: Plot,
    llm: LLM,
    examples: list[Plan],
    round_index: int,
    previous_failures: list[str] | None = None,
) -> DesignerResult:
    """One designer call (with one self-repair retry on schema failure)."""
    messages = build_designer_prompt(brief, plot, examples, round_index,
                                     previous_failures)
    last_err: str | None = None
    for attempt in range(2):
        if last_err:
            messages = messages + [
                {"role": "user",
                 "content": f"Your previous response failed validation: {last_err}\n"
                            "Please output ONLY a corrected JSON object."}
            ]
        resp = llm.complete(messages,
                            response_format={"type": "json_object"},
                            temperature=0.2,
                            max_tokens=4096)
        try:
            data = _extract_json(resp.text)
            rooms = _rooms_from_spec(data.get("rooms", []), plot)
            plan = _assemble_plan(rooms, brief, plot)
            return DesignerResult(plan=plan, llm=resp, retries=attempt)
        except (ValueError, ValidationError) as e:
            last_err = str(e)[:400]
            logger.warning("designer attempt %d: %s", attempt + 1, last_err)
    raise DesignerError(f"designer failed twice: {last_err}")


# Facing is stashed back on the plot by the caller (already in `plot`).
__all__ = ["DesignerError", "DesignerResult", "design_once", "Facing"]
