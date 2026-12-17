"""Run the rule engine against a plan file and print a report.

Usage:
    python -m app.scripts.check_plan ..\\plan_library\\sample_03_overlap.json
    python -m app.scripts.check_plan ..\\plan_library\\sample_03_overlap.json --json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..engine import check_plan
from ..models.plan import Plan


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path, help="path to a Plan JSON file")
    ap.add_argument("--json", action="store_true",
                    help="emit the report as JSON instead of a text table")
    ap.add_argument("--authority", default="LDA",
                    help="authority filter (default: LDA)")
    args = ap.parse_args()

    plan = Plan.model_validate(json.loads(args.plan.read_text(encoding="utf-8")))
    report = check_plan(plan, authority=args.authority)
    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        print(report.text_summary())


if __name__ == "__main__":
    main()
