"""Library loading and nearest-plan retrieval.

Design decision: simple weighted L1 over hand-picked features, no FAISS.
With ~20 library plans, a Python-side linear scan runs in microseconds
and is far more legible than any approximate-nearest-neighbour index.
We would revisit FAISS only if the library passes a few hundred plans AND
the features become high-dimensional (e.g. learned embeddings).

See /docs/decisions.md for the rationale.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

from ..models.plan import Brief, Plan, Plot
from .features import Features, distance, features_from_brief, features_from_plan

DEFAULT_LIBRARY_DIR = Path(__file__).resolve().parents[3] / "plan_library"


class LibraryPlan(NamedTuple):
    path: Path
    plan: Plan
    features: Features


class Match(NamedTuple):
    plan: Plan
    path: Path
    score: float
    features: Features


def load_library(
    library_dir: Path | None = None, glob: str = "lib_*.json"
) -> list[LibraryPlan]:
    """Load every `lib_*.json` under the given directory.

    Malformed plans are reported in the traceback — this is a startup-time
    load, not a request-time operation, so loud failure is right.
    """
    directory = library_dir if library_dir is not None else DEFAULT_LIBRARY_DIR
    out: list[LibraryPlan] = []
    for path in sorted(directory.glob(glob)):
        data = json.loads(path.read_text(encoding="utf-8"))
        plan = Plan.model_validate(data)
        out.append(LibraryPlan(path=path, plan=plan, features=features_from_plan(plan)))
    return out


def find_similar(
    brief: Brief,
    plot: Plot,
    k: int = 3,
    library: list[LibraryPlan] | None = None,
) -> list[Match]:
    """Return up to k library plans, nearest first, by weighted distance."""
    lib = library if library is not None else load_library()
    brief_f = features_from_brief(brief, plot)
    scored = [
        Match(plan=lp.plan, path=lp.path, features=lp.features,
              score=distance(brief_f, lp.features))
        for lp in lib
    ]
    scored.sort(key=lambda m: m.score)
    return scored[:k]
