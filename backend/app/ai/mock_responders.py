"""Mock LLM responders for tests and offline eval runs.

`library_responder(brief, plot)` returns a callable that watches the
messages stream, figures out whether the current prompt is a brief-parse
or a designer call, and returns a plausible JSON response.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable

from ..library.retrieval import load_library
from ..models.plan import Brief, Plot


def _brief_json_from_text(text: str) -> dict:
    """Best-effort structured parse: regex for bedrooms, else default."""
    out: dict = {"missing_fields": []}
    # Bedrooms
    m = re.search(r"(\d+)\s*(?:bed(?:room)?s?|kamray|kamra|kamray)\b",
                  text, re.IGNORECASE)
    if m:
        out["bedrooms"] = int(m.group(1))
    else:
        out["missing_fields"].append("bedrooms")

    # Attached baths
    if re.search(r"attached", text, re.IGNORECASE):
        out["attached_baths"] = 1

    # Common amenities
    out["needs_drawing_room"] = bool(re.search(r"drawing", text, re.IGNORECASE))
    out["needs_tv_lounge"] = bool(re.search(r"tv\s*lounge|lounge", text, re.IGNORECASE))
    out["needs_car_porch"] = bool(re.search(r"car\s*porch|porch|parking", text, re.IGNORECASE))
    out["needs_servant_quarter"] = bool(re.search(r"servant", text, re.IGNORECASE))
    out["needs_sehan"] = bool(re.search(r"sehan|courtyard|aangan", text, re.IGNORECASE))
    out["needs_prayer_room"] = bool(re.search(r"prayer|namaz|janamaz", text, re.IGNORECASE))
    out["needs_lawn"] = bool(re.search(r"lawn|garden|grass", text, re.IGNORECASE))

    # Kitchen type
    if re.search(r"open\s*kitchen", text, re.IGNORECASE):
        out["kitchen_type"] = "open"

    return out


def _designer_json_from_plan(plan) -> dict:
    """Serialise a library Plan as the rooms-only JSON the designer returns."""
    name_by_id = {str(r.id): r.name for f in plan.floors for r in f.rooms}
    rooms = []
    for f in plan.floors:
        for r in f.rooms:
            xs = [p.x for p in r.polygon.outer]
            ys = [p.y for p in r.polygon.outer]
            rooms.append({
                "name": r.name,
                "type": r.type.value,
                "x1": min(xs), "y1": min(ys),
                "x2": max(xs), "y2": max(ys),
                "attached_to": (name_by_id.get(str(r.attached_to))
                                if r.attached_to else None),
            })
    return {"rooms": rooms}


def library_responder(
    brief: Brief | None = None,
    plot: Plot | None = None,
) -> Callable[[list[dict[str, str]]], str]:
    """Return a responder that mimics an ideal LLM by returning the
    retrieval top-1 plan for the designer prompt, and a parsed brief for
    the brief-parse prompt.
    """
    library = load_library()

    def respond(messages: list[dict[str, str]]) -> str:
        system = messages[0].get("content", "") if messages else ""
        user = messages[-1].get("content", "") if messages else ""

        if "parse" in system.lower() and "brief" in system.lower():
            return json.dumps(_brief_json_from_text(user))

        # Designer path: pick the top-1 library match.
        from ..library.retrieval import find_similar
        if brief is not None and plot is not None:
            top = find_similar(brief, plot, k=1, library=library)
            if top:
                return json.dumps(_designer_json_from_plan(top[0].plan))

        # Fallback: first library plan.
        return json.dumps(_designer_json_from_plan(library[0].plan))

    return respond
