"""The design loop: draft -> check -> score -> decide -> (loop | stop).

A small hand-rolled state machine.  Semantics mirror what LangGraph would
give us for a linear loop with retry, without the extra dependency.
See /docs/decisions.md Phase 4 for why we didn't pull in langgraph.

Stop conditions, in order:
  1. All HARD rules pass AND score >= threshold -> success.
  2. After MAX_ROUNDS iterations -> return best plan + unresolved findings.
  3. If the LLM errors twice in a row -> library-retrieval fallback via
     adapt_to_plot, scored and returned.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from ..engine import check_plan
from ..geometry.openings import place_default_openings
from ..geometry.walls import regenerate_walls
from ..library.adapt import adapt_to_plot
from ..library.retrieval import find_similar, load_library
from ..models.compliance import ComplianceReport
from ..models.plan import Brief, Plan, Plot
from .designer import DesignerError, design_once
from .evaluator import ScoreBreakdown, score_plan
from .llm import LLM, default_llm

logger = logging.getLogger(__name__)


MAX_ROUNDS = 10
DEFAULT_SCORE_THRESHOLD = 80.0
EXAMPLES_PER_ROUND = 3


@dataclass
class LogEntry:
    round: int
    at_s: float
    kind: str                # "design" | "check" | "fallback" | "stop" | "error"
    message: str
    score: float | None = None


@dataclass
class LoopResult:
    plan: Plan
    report: ComplianceReport
    score: ScoreBreakdown
    rounds: int
    log: list[LogEntry]
    best_round: int
    all_hard_passed: bool
    used_fallback: bool
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_cost_usd: float = 0.0
    duration_s: float = 0.0


@dataclass
class _LoopState:
    brief: Brief
    plot: Plot
    best_plan: Plan | None = None
    best_report: ComplianceReport | None = None
    best_score: ScoreBreakdown | None = None
    best_round: int = 0
    log: list[LogEntry] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    used_fallback: bool = False


def _hard_failures(report: ComplianceReport) -> list[str]:
    return [f.message for f in report.legal
            if (not f.provisional) and f.status == "fail"]


def _all_hard_pass(report: ComplianceReport) -> bool:
    return not _hard_failures(report)


def _fix_hints(report: ComplianceReport, limit: int = 8) -> list[str]:
    out: list[str] = []
    for f in report.legal:
        if f.status == "fail" and not f.provisional:
            out.append(f"[LEGAL] {f.message}" + (f"  (fix: {f.fix_hint})" if f.fix_hint else ""))
    for f in report.recommendations:
        if f.status == "fail":
            out.append(f"[ADVICE] {f.message}" + (f"  (fix: {f.fix_hint})" if f.fix_hint else ""))
    return out[:limit]


def _library_fallback(brief: Brief, plot: Plot) -> tuple[Plan, bool]:
    """Return (plan, adapted?).  Finds the nearest library plan and either
    uses it directly (plot matches) or axis-aligned-scales it onto the user's
    plot.  Walls and openings are regenerated."""
    library = load_library()
    matches = find_similar(brief, plot, k=1, library=library)
    if not matches:
        raise RuntimeError("library fallback: library is empty")
    base = matches[0].plan
    try:
        plan = adapt_to_plot(base, plot.width_ft, plot.depth_ft)
        adapted = True
    except Exception as e:
        logger.warning("adapt_to_plot failed (%s); using base plan as-is", e)
        plan = base
        adapted = False
    plan.walls = regenerate_walls(plan)
    plan.openings = place_default_openings(plan)
    return plan, adapted


def run_loop(
    brief: Brief,
    plot: Plot,
    llm: LLM | None = None,
    max_rounds: int = MAX_ROUNDS,
    score_threshold: float = DEFAULT_SCORE_THRESHOLD,
) -> LoopResult:
    """Run the design loop and return the best plan found.

    Never raises; on catastrophic failure a library-fallback plan is used.
    """
    t0 = time.monotonic()
    llm = llm or default_llm()
    state = _LoopState(brief=brief, plot=plot)
    library = load_library()
    examples = [m.plan for m in
                find_similar(brief, plot, k=EXAMPLES_PER_ROUND, library=library)]

    previous_failures: list[str] | None = None
    consecutive_errors = 0

    for round_index in range(1, max_rounds + 1):
        try:
            result = design_once(brief, plot, llm, examples, round_index,
                                 previous_failures)
            consecutive_errors = 0
        except (DesignerError, Exception) as e:
            consecutive_errors += 1
            state.log.append(LogEntry(
                round=round_index, at_s=round(time.monotonic() - t0, 2),
                kind="error", message=f"designer failed: {e}",
            ))
            if consecutive_errors >= 2:
                state.log.append(LogEntry(
                    round=round_index, at_s=round(time.monotonic() - t0, 2),
                    kind="fallback",
                    message="LLM errored twice in a row — using library fallback",
                ))
                plan, _ = _library_fallback(brief, plot)
                report = check_plan(plan)
                sb = score_plan(plan, report, brief)
                state.best_plan = plan
                state.best_report = report
                state.best_score = sb
                state.best_round = round_index
                state.used_fallback = True
                break
            continue

        state.prompt_tokens += result.llm.prompt_tokens
        state.completion_tokens += result.llm.completion_tokens
        state.cost_usd += result.llm.cost_usd

        state.log.append(LogEntry(
            round=round_index, at_s=round(time.monotonic() - t0, 2),
            kind="design",
            message=f"Round {round_index}: designer produced "
                    f"{sum(len(f.rooms) for f in result.plan.floors)} rooms"
                    + (f" (self-repaired after {result.retries} attempt(s))"
                       if result.retries else ""),
        ))

        report = check_plan(result.plan)
        sb = score_plan(result.plan, report, brief)

        hard_fail = _hard_failures(report)
        note = (f"legal={report.legal_summary.passed}/{report.legal_summary.total} "
                f"advice={report.recommendations_summary.passed}/{report.recommendations_summary.total} "
                f"score={sb.total:.1f}")
        if hard_fail:
            note = "HARD FAIL: " + "; ".join(hard_fail[:3])[:140] + "  |  " + note
        state.log.append(LogEntry(
            round=round_index, at_s=round(time.monotonic() - t0, 2),
            kind="check", message=f"Round {round_index}: {note}", score=sb.total,
        ))

        if (state.best_score is None) or (sb.total > state.best_score.total):
            state.best_plan = result.plan
            state.best_report = report
            state.best_score = sb
            state.best_round = round_index

        if _all_hard_pass(report) and sb.total >= score_threshold:
            state.log.append(LogEntry(
                round=round_index, at_s=round(time.monotonic() - t0, 2),
                kind="stop",
                message=f"All hard rules pass and score {sb.total:.1f} "
                        f">= threshold {score_threshold:.0f}",
                score=sb.total,
            ))
            break

        previous_failures = _fix_hints(report)

    if state.best_plan is None:
        # Both LLM and loop produced nothing — fallback.
        plan, _ = _library_fallback(brief, plot)
        report = check_plan(plan)
        sb = score_plan(plan, report, brief)
        state.best_plan = plan
        state.best_report = report
        state.best_score = sb
        state.best_round = max_rounds
        state.used_fallback = True
        state.log.append(LogEntry(
            round=max_rounds, at_s=round(time.monotonic() - t0, 2),
            kind="fallback",
            message="No valid LLM plan after all rounds — using library fallback",
        ))

    duration = time.monotonic() - t0
    return LoopResult(
        plan=state.best_plan,
        report=state.best_report,
        score=state.best_score,
        rounds=state.best_round,
        log=state.log,
        best_round=state.best_round,
        all_hard_passed=_all_hard_pass(state.best_report),
        used_fallback=state.used_fallback,
        total_prompt_tokens=state.prompt_tokens,
        total_completion_tokens=state.completion_tokens,
        total_cost_usd=state.cost_usd,
        duration_s=round(duration, 2),
    )
