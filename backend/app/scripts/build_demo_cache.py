"""Pre-build the Phase 10 demo-cache files.

Runs the AI loop over the first 5 briefs under /tests/briefs/ using the
library-responder MockLLM (so results are reproducible and don't burn
tokens), then writes one JSON per brief into backend/demo_cache/.

When NAQSHA_DEMO_MODE=1 the live /plans/generate handler looks here
before touching the real LLM — so the FYP demo stays up even if Groq
is down or the laptop is offline.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.scripts.build_demo_cache
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.ai.brief import parse_brief
from app.ai.llm import MockLLM
from app.ai.loop import run_loop
from app.ai.mock_responders import library_responder
from app.api.demo_cache import CACHE_DIR
from app.models.plan import Facing, Plot

REPO_ROOT = Path(__file__).resolve().parents[3]
BRIEFS_DIR = REPO_ROOT / "tests" / "briefs"


def _keywords(text: str) -> list[str]:
    """Pull a few distinguishing substrings for matching the user's
    text at demo time."""
    lo = text.lower()
    kws = []
    # bedrooms
    m = re.search(r"(\d+)\s*bed", lo)
    if m:
        kws.append(f"{m.group(1)} bed")
    for s in [
        "south-facing", "north-facing", "east-facing", "west-facing",
        "drawing", "sehan", "servant", "prayer", "store", "porch",
        "attached", "lawn",
    ]:
        if s in lo:
            kws.append(s)
    return kws[:5]


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    briefs = sorted(BRIEFS_DIR.glob("brief_*.json"))[:5]
    if not briefs:
        print("no briefs found")
        return
    for p in briefs:
        data = json.loads(p.read_text(encoding="utf-8"))
        facing = Facing(data.get("facing", "S"))
        text = data["text"]

        # Fake LLM for brief-parsing stage: library_responder handles it.
        parse_llm = MockLLM(responder=library_responder())
        parsed = parse_brief(text, parse_llm)
        plot = Plot(
            width_ft=25.0, depth_ft=45.0, facing=facing,
            road_sides=["front"], authority="LDA",
        )
        designer_llm = MockLLM(responder=library_responder(parsed.brief, plot))
        result = run_loop(parsed.brief, plot, designer_llm,
                          max_rounds=3, score_threshold=70.0)
        entry = {
            "brief_text_contains": _keywords(text),
            "facing": facing.value,
            "plan": json.loads(result.plan.model_dump_json()) if result.plan else None,
            "report": json.loads(result.report.model_dump_json()) if result.report else None,
        }
        if not entry["plan"]:
            print(f"skip {p.name}: no plan")
            continue
        out_path = CACHE_DIR / p.name
        out_path.write_text(
            json.dumps(entry, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"wrote {out_path.name}  keys={entry['brief_text_contains']}")


if __name__ == "__main__":
    main()
