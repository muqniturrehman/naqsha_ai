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


# The three one-click cards on the landing page (frontend/src/lib/demoBriefs.ts).
# Keep the text identical: each entry also stores the whole text as a match
# key, so a card click always beats the looser eval-brief entries.
LANDING_CARDS = [
    ("card_family", "S",
     "5 marla, south-facing, 2 bedrooms with attached bath for the master, drawing room near the gate, TV lounge, store and a car porch."),
    ("card_sehan", "N",
     "5 marla, north-facing, 2 bedrooms with attached baths, sehan in the middle, drawing room and a car porch."),
    ("card_compact", "E",
     "5 marla, east-facing, 2 bedrooms, drawing room with guest bath, dining, TV lounge, car porch."),
]


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    briefs = sorted(BRIEFS_DIR.glob("brief_*.json"))[:5]
    if not briefs:
        print("no briefs found")
        return
    jobs = [(p.name, json.loads(p.read_text(encoding="utf-8")), False) for p in briefs]
    jobs += [(f"{cid}.json", {"facing": f, "text": t}, True) for cid, f, t in LANDING_CARDS]
    for name, data, is_card in jobs:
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
        keys = _keywords(text)
        if is_card:
            keys = [text.lower().strip()] + keys
        entry = {
            "brief_text_contains": keys,
            "facing": facing.value,
            "plan": json.loads(result.plan.model_dump_json()) if result.plan else None,
            "report": json.loads(result.report.model_dump_json()) if result.report else None,
        }
        if not entry["plan"]:
            print(f"skip {name}: no plan")
            continue
        out_path = CACHE_DIR / name
        out_path.write_text(
            json.dumps(entry, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"wrote {out_path.name}  keys={entry['brief_text_contains']}")


if __name__ == "__main__":
    main()
