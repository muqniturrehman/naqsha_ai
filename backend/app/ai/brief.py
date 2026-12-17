"""Natural-language brief parser.

The LLM is prompted to emit a strict JSON object matching `Brief`.  If any
critical field is missing the caller receives a `missing_fields` list and
should ask the user instead of letting the model guess (CLAUDE.md rule
"never silently patch LLM output").
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from pydantic import ValidationError

from ..models.plan import Brief
from .llm import LLM

CRITICAL_FIELDS = ("bedrooms",)   # plot size is set elsewhere from the UI


_PARSE_SYSTEM = """You parse a Pakistani homeowner's brief for a 5 marla house
in Lahore into strict JSON.  The input may mix English and Roman Urdu
(kamray = bedrooms, baath/ghusal = bathroom, sehan = courtyard, gate ke paas = near entrance).

Return ONLY a JSON object with these fields (all optional, use defaults if the
brief doesn't say):
  bedrooms (int, default 3), bathrooms (int, default = bedrooms),
  attached_baths (int, default 1),
  needs_drawing_room (bool, default true), needs_tv_lounge (bool, default true),
  needs_dining (bool, default true), needs_car_porch (bool, default true),
  needs_servant_quarter (bool, default false), needs_store (bool, default true),
  needs_lawn (bool, default false), needs_sehan (bool, default false),
  needs_prayer_room (bool, default false),
  kitchen_type ("open"|"closed", default "closed"),
  floors (int, default 1),
  special_notes (string, optional free-form),
  missing_fields (list of strings: critical fields the user didn't specify;
    use "bedrooms" when the brief gives no bedroom count explicitly).

Output a single JSON object, no commentary, no code fences.
"""


@dataclass
class ParsedBrief:
    brief: Brief
    missing_fields: list[str]
    raw_llm_text: str


def _extract_json(text: str) -> dict:
    """Find the first balanced {...} block in the response; fence-tolerant."""
    # Strip ```json ... ``` fences if present.
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        return json.loads(fenced.group(1))
    # Otherwise first balanced braces.
    start = text.find("{")
    if start < 0:
        raise ValueError(f"no JSON object in LLM response: {text[:200]!r}")
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("unterminated JSON object in LLM response")


def parse_brief(text: str, llm: LLM) -> ParsedBrief:
    """Parse a natural-language brief into a structured Brief."""
    text = (text or "").strip()
    if not text:
        return ParsedBrief(
            brief=Brief(raw_text=""),
            missing_fields=list(CRITICAL_FIELDS),
            raw_llm_text="",
        )
    resp = llm.complete(
        messages=[
            {"role": "system", "content": _PARSE_SYSTEM},
            {"role": "user", "content": text},
        ],
        response_format={"type": "json_object"},
        temperature=0.0,
        max_tokens=512,
    )
    data = _extract_json(resp.text)

    missing = list(data.pop("missing_fields", None) or [])
    # Trust the LLM's claim but also enforce: if bedrooms wasn't in the input
    # and wasn't supplied by the LLM, add it.
    if "bedrooms" not in data and "bedrooms" not in missing:
        if not re.search(
            r"\b\d+\s*(?:bed(?:room)?s?|kamray|kamra|teen|do|chaar)\b",
            text, re.IGNORECASE,
        ) and not re.search(
            r"\b(?:teen|do|chaar|char)\s*(?:bed|kamray|kamra)",
            text, re.IGNORECASE,
        ):
            missing.append("bedrooms")

    data["raw_text"] = text
    try:
        brief = Brief.model_validate(data)
    except ValidationError as e:
        # Strict schema failure: do NOT silently patch.  Raise so the
        # loop can decide whether to retry or fallback.
        raise ValueError(f"brief JSON failed schema: {e}") from e

    return ParsedBrief(brief=brief, missing_fields=missing, raw_llm_text=resp.text)
