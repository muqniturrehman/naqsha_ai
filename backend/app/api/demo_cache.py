"""Phase 10 demo safety: serve cached generations for the five demo
briefs when `NAQSHA_DEMO_MODE=1`.

Shape of a cached entry (JSON on disk under backend/demo_cache/):
    {
      "brief_text_contains": ["3 bedrooms", "sehan"],   # substrings
      "facing": "N",                                      # optional
      "plan": { ... full Plan JSON ... },
      "report": { ... ComplianceReport JSON ... }
    }

Matching is intentionally loose — the brief the user types does not
have to be byte-identical. If no entry matches, demo mode falls back
to the live loop (which may, in turn, fall back to the library
responder if no API key is set).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from ..models.compliance import ComplianceReport
from ..models.plan import Brief, Plan, Plot

logger = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parents[2] / "demo_cache"


def _load_entries() -> list[dict[str, Any]]:
    if not CACHE_DIR.exists():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(CACHE_DIR.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            logger.warning("demo_cache: bad JSON in %s: %s", p.name, e)
            continue
        if "plan" not in data:
            continue
        data.setdefault("brief_text_contains", [])
        out.append(data)
    return out


def _score(entry: dict[str, Any], brief: Brief, plot: Plot) -> int:
    score = 0
    text = (brief.raw_text or "").lower()
    for s in entry.get("brief_text_contains", []):
        if str(s).lower() in text:
            score += 2
    want_facing = entry.get("facing")
    if want_facing and plot.facing.value == want_facing:
        score += 1
    return score


def find_cached(brief: Brief, plot: Plot) -> tuple[Plan, ComplianceReport] | None:
    """Return a cached (plan, report) if the brief matches one on disk."""
    entries = _load_entries()
    best: tuple[int, dict[str, Any]] | None = None
    for e in entries:
        s = _score(e, brief, plot)
        if s > 0 and (best is None or s > best[0]):
            best = (s, e)
    if not best:
        return None

    entry = best[1]
    try:
        plan = Plan.model_validate(entry["plan"])
    except Exception as e:
        logger.warning("demo_cache: plan JSON invalid: %s", e)
        return None
    report = None
    if "report" in entry:
        try:
            report = ComplianceReport.model_validate(entry["report"])
        except Exception as e:
            logger.warning("demo_cache: report JSON invalid: %s", e)
    if report is None:
        # Re-check on the fly so cached plans still exercise the engine.
        from ..engine import check_plan
        report = check_plan(plan)
    return plan, report


__all__ = ["find_cached", "CACHE_DIR"]
