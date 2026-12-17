"""In-memory async job store + SSE event queues.

A job runs `app.ai.loop.run_loop` on a background thread (the loop is
sync and performs blocking urllib calls).  Each `LogEntry` the loop
appends is also pushed onto an `asyncio.Queue` so the SSE endpoint can
stream it; the final `JobResult` is pushed as a `"done"` event.

Upgrade path (documented in /docs/decisions.md): swap `_JOBS` for Redis
Streams and run the task in a worker (RQ/Arq).  The public surface
(`create_job`, `JobStore.get`, `JobStore.events`) stays the same.
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from ..ai.llm import LLM
from ..ai.loop import run_loop
from ..models.plan import Brief, Plot

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


@dataclass
class JobEntry:
    job_id: str
    brief: Brief
    plot: Plot
    created_at: datetime
    state: str = "queued"                   # queued | running | done | error
    rounds_run: int = 0
    result: dict[str, Any] | None = None
    error: str | None = None
    _queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    _done: asyncio.Event = field(default_factory=asyncio.Event)


class JobStore:
    """Tiny in-process job store.  Not thread-safe across event loops."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobEntry] = {}

    def create(self, brief: Brief, plot: Plot) -> JobEntry:
        job_id = uuid.uuid4().hex
        entry = JobEntry(
            job_id=job_id, brief=brief, plot=plot,
            created_at=_utcnow(),
        )
        self._jobs[job_id] = entry
        return entry

    def get(self, job_id: str) -> JobEntry | None:
        return self._jobs.get(job_id)

    def forget(self, job_id: str) -> None:
        self._jobs.pop(job_id, None)

    def all(self) -> list[JobEntry]:
        return list(self._jobs.values())


_STORE = JobStore()


def store() -> JobStore:
    return _STORE


# ---------- running jobs ----------

async def _push(entry: JobEntry, kind: str, data: dict[str, Any]) -> None:
    await entry._queue.put({"event": kind, "data": data})


def _run_sync(entry: JobEntry, llm: LLM, max_rounds: int, score_threshold: float,
              loop: asyncio.AbstractEventLoop, after_log_count: list[int]) -> None:
    """Executes on a worker thread (via to_thread).  Streams LogEntry events
    back to the asyncio event loop via thread-safe `call_soon_threadsafe`."""

    # Monkey-patch log append to push events.  We wrap LoopResult by calling
    # run_loop and then inspecting `result.log` after each round via polling:
    # simpler to just run to completion and emit the whole log at the end,
    # but we WANT per-round events for SSE.  Compromise: capture the log
    # list by sharing a reference, and poll with a thread.
    #
    # Easier path: run_loop is fast enough to accept full-log emission at
    # the end.  We still push one event per LogEntry after the fact so SSE
    # clients see structure.
    # Phase 10 demo safety: when NAQSHA_DEMO_MODE is on, try to serve
    # one of the cached plans before touching the LLM. If nothing
    # matches the brief we fall through to the live loop.
    from ..config import settings
    cached_result = None
    if settings.demo_mode:
        from .demo_cache import find_cached
        try:
            cached = find_cached(entry.brief, entry.plot)
        except Exception as e:  # pragma: no cover
            logger.warning("demo_cache lookup failed: %s", e)
            cached = None
        if cached:
            plan, report = cached
            from ..ai.evaluator import ScoreBreakdown
            from ..ai.loop import LogEntry, LoopResult
            cached_result = LoopResult(
                plan=plan, report=report,
                score=ScoreBreakdown(hard_rules=100.0),
                rounds=0,
                log=[LogEntry(
                    round=0, at_s=0.0, kind="cache",
                    message="Served from demo_cache (NAQSHA_DEMO_MODE=1).",
                    score=100.0,
                )],
                best_round=0,
                all_hard_passed=report.is_legally_compliant,
                used_fallback=False,
                duration_s=0.0,
            )
            logger.info("demo_cache hit for job %s", entry.job_id)

    try:
        result = cached_result or run_loop(
            entry.brief, entry.plot, llm=llm,
            max_rounds=max_rounds, score_threshold=score_threshold,
        )
    except Exception as e:  # pragma: no cover
        logger.exception("job %s failed", entry.job_id)
        entry.state = "error"
        entry.error = str(e)
        asyncio.run_coroutine_threadsafe(
            _push(entry, "error", {"message": str(e)}), loop,
        )
        asyncio.run_coroutine_threadsafe(_finish(entry), loop)
        return

    # Emit a round event per LogEntry.
    for i, log in enumerate(result.log, start=1):
        payload = {
            "round": log.round, "at_s": log.at_s, "kind": log.kind,
            "message": log.message, "score": log.score,
        }
        asyncio.run_coroutine_threadsafe(
            _push(entry, "round", payload), loop,
        )
        after_log_count[0] = i

    # Final result payload.
    entry.rounds_run = result.rounds
    entry.result = {
        "state": "done",
        "plan": json.loads(result.plan.model_dump_json()) if result.plan else None,
        "report": json.loads(result.report.model_dump_json()) if result.report else None,
        "score": result.score.as_dict() if result.score else None,
        "rounds": result.rounds,
        "duration_s": result.duration_s,
        "all_hard_passed": result.all_hard_passed,
        "used_fallback": result.used_fallback,
        "total_prompt_tokens": result.total_prompt_tokens,
        "total_completion_tokens": result.total_completion_tokens,
        "total_cost_usd": result.total_cost_usd,
        "log": [
            {"round": e.round, "at_s": e.at_s, "kind": e.kind,
             "message": e.message, "score": e.score}
            for e in result.log
        ],
    }
    entry.state = "done"
    asyncio.run_coroutine_threadsafe(
        _push(entry, "done", {"summary": {
            "rounds": result.rounds, "score": result.score.total if result.score else None,
            "all_hard_passed": result.all_hard_passed,
            "used_fallback": result.used_fallback,
        }}), loop,
    )
    asyncio.run_coroutine_threadsafe(_finish(entry), loop)


async def _finish(entry: JobEntry) -> None:
    entry._done.set()
    await entry._queue.put({"event": "__end__", "data": {}})


async def start_job(entry: JobEntry, llm: LLM, max_rounds: int,
                    score_threshold: float) -> None:
    """Launch the job as a background thread + asyncio task."""
    entry.state = "running"
    loop = asyncio.get_running_loop()
    # Return control immediately — run the sync work in a worker thread.
    asyncio.create_task(asyncio.to_thread(
        _run_sync, entry, llm, max_rounds, score_threshold, loop, [0],
    ))


async def iter_events(entry: JobEntry):
    """Async generator yielding (event_name, data_dict) until the job ends."""
    while True:
        event = await entry._queue.get()
        if event["event"] == "__end__":
            return
        yield event["event"], event["data"]
