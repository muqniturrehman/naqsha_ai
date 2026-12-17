"""Run the AI design loop over every brief in /tests/briefs and write
/docs/eval_results.md with headline metrics.

If OPENAI_API_KEY is set (and not "changeme") the real LLM is used.
Otherwise the MockLLM-with-library-responder is used and the report is
clearly labelled as mock-sourced.

Usage:
    python -m app.scripts.eval_briefs
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

from ..ai.brief import parse_brief
from ..ai.llm import MockLLM, OpenAIClient
from ..ai.loop import run_loop
from ..ai.mock_responders import library_responder
from ..models.plan import Facing, Plot

REPO_ROOT = Path(__file__).resolve().parents[3]
BRIEFS_DIR = REPO_ROOT / "tests" / "briefs"
OUTPUT = REPO_ROOT / "docs" / "eval_results.md"


def _llm_is_real() -> bool:
    key = os.getenv("OPENAI_API_KEY", "")
    return bool(key) and key != "changeme"


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(round((p / 100) * (len(s) - 1)))))
    return s[k]


def main() -> int:
    briefs = sorted(BRIEFS_DIR.glob("brief_*.json"))
    if not briefs:
        print(f"No brief files under {BRIEFS_DIR}", file=sys.stderr)
        return 1

    using_real = _llm_is_real()
    print(f"Found {len(briefs)} briefs. Mode: "
          f"{'REAL LLM (' + os.getenv('OPENAI_MODEL','?') + ')' if using_real else 'MOCK LLM'}")

    rows: list[dict] = []
    fail_counter: Counter[str] = Counter()
    t_start = time.monotonic()

    for i, path in enumerate(briefs, start=1):
        data = json.loads(path.read_text(encoding="utf-8"))
        text = data["text"]
        facing = Facing(data["facing"])
        plot = Plot(width_ft=25.0, depth_ft=45.0, facing=facing)

        # Parse the brief.
        if using_real:
            parse_llm = OpenAIClient()
        else:
            parse_llm = MockLLM(responder=library_responder())
        try:
            parsed = parse_brief(text, parse_llm)
        except Exception as e:
            rows.append({
                "name": path.stem, "status": "parse_error",
                "err": str(e)[:160], "rounds": 0, "duration_s": 0.0,
                "score": 0.0, "hard": False, "fallback": False,
                "tokens_in": 0, "tokens_out": 0, "cost": 0.0,
                "missing": [],
            })
            continue

        # Design loop.
        if using_real:
            loop_llm = OpenAIClient()
        else:
            loop_llm = MockLLM(responder=library_responder(parsed.brief, plot))
        try:
            result = run_loop(parsed.brief, plot, llm=loop_llm, max_rounds=10)
        except Exception as e:
            rows.append({
                "name": path.stem, "status": f"loop_error: {e}"[:160],
                "rounds": 0, "duration_s": 0.0, "score": 0.0,
                "hard": False, "fallback": False,
                "tokens_in": 0, "tokens_out": 0, "cost": 0.0,
                "missing": parsed.missing_fields,
            })
            continue

        for f in result.report.legal:
            if f.status == "fail" and not f.provisional:
                fail_counter[f.rule_id] += 1
        for f in result.report.recommendations:
            if f.status == "fail":
                fail_counter[f.rule_id] += 1

        rows.append({
            "name": path.stem,
            "status": "ok",
            "rounds": result.rounds,
            "duration_s": result.duration_s,
            "score": result.score.total,
            "hard": result.all_hard_passed,
            "fallback": result.used_fallback,
            "tokens_in": result.total_prompt_tokens,
            "tokens_out": result.total_completion_tokens,
            "cost": result.total_cost_usd,
            "missing": parsed.missing_fields,
        })
        print(f"  [{i:>2}/{len(briefs)}] {path.stem}: "
              f"score={result.score.total:.1f} hard={'Y' if result.all_hard_passed else 'N'} "
              f"rounds={result.rounds} t={result.duration_s:.1f}s "
              f"{'(fallback)' if result.used_fallback else ''}")

    total_time = time.monotonic() - t_start

    ok_rows = [r for r in rows if r["status"] == "ok"]
    hard_pass = [r for r in ok_rows if r["hard"]]
    pass_in_2 = [r for r in hard_pass if r["rounds"] <= 2]
    durations = [r["duration_s"] for r in ok_rows]
    scores = [r["score"] for r in ok_rows]
    tokens_in = sum(r["tokens_in"] for r in ok_rows)
    tokens_out = sum(r["tokens_out"] for r in ok_rows)
    total_cost = sum(r["cost"] for r in ok_rows)

    # ---------- write markdown ----------
    lines: list[str] = []
    lines.append("# Phase 4 — eval results\n")
    if using_real:
        lines.append(f"**Source:** real LLM API — model "
                     f"`{os.getenv('OPENAI_MODEL', '?')}` "
                     f"at `{os.getenv('OPENAI_BASE_URL', '?')}`\n")
    else:
        lines.append(
            "**Source:** MOCK LLM — no OPENAI_API_KEY was set when this eval "
            "ran, so the mock responder was used. The mock always returns the "
            "nearest library plan for the brief, so these numbers describe the "
            "**loop + geometry + rule-engine pipeline**, not real model "
            "quality. To get real numbers, set OPENAI_API_KEY in backend/.env "
            "and re-run `python -m app.scripts.eval_briefs`.\n"
        )
    lines.append(f"**Briefs run:** {len(rows)}   "
                 f"**Wall-clock:** {total_time:.1f} s\n")

    # Headline metrics.
    denom = max(1, len(rows))
    lines.append("## Headline\n")
    lines.append(f"- All hard rules pass: **{len(hard_pass)}/{len(rows)} "
                 f"({100*len(hard_pass)/denom:.0f}%)**")
    lines.append(f"- Hard pass within 2 rounds: **{len(pass_in_2)}/{len(rows)} "
                 f"({100*len(pass_in_2)/denom:.0f}%)**  (target >= 80%)")
    lines.append(f"- Fallback used: {sum(1 for r in ok_rows if r['fallback'])}/{len(rows)}")
    lines.append(f"- Score mean: {sum(scores)/len(scores):.1f}  "
                 f"median: {_percentile(scores, 50):.1f}  "
                 f"p10: {_percentile(scores, 10):.1f}")
    lines.append(f"- Duration p50: {_percentile(durations, 50):.1f} s  "
                 f"p90: {_percentile(durations, 90):.1f} s  "
                 f"(target p90 < 120 s)")
    lines.append(f"- Tokens total — in: {tokens_in:,}, out: {tokens_out:,}; "
                 f"est. cost: ${total_cost:.4f}\n")

    # Most common failing rules.
    lines.append("## Most common failing rules\n")
    if fail_counter:
        for rule_id, n in fail_counter.most_common(10):
            lines.append(f"- `{rule_id}` — failed in {n} briefs")
    else:
        lines.append("- (none)")
    lines.append("")

    # Per-brief table.
    lines.append("## Per-brief table\n")
    lines.append("| Brief | Status | Hard | Rounds | Score | Time (s) | "
                 "Fallback | Tokens in/out | Missing fields |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        missing = ", ".join(r.get("missing", [])) or "-"
        lines.append(
            f"| {r['name']} | {r['status']} "
            f"| {'PASS' if r.get('hard') else 'FAIL'} "
            f"| {r.get('rounds', '-')} "
            f"| {r.get('score', 0):.1f} "
            f"| {r.get('duration_s', 0):.1f} "
            f"| {'yes' if r.get('fallback') else 'no'} "
            f"| {r.get('tokens_in', 0)}/{r.get('tokens_out', 0)} "
            f"| {missing} |"
        )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
