"""Validate every library plan against the schema + rule engine.

Prints a one-line summary per plan.  Exit code 1 if any plan fails the
hard geometry rules (overlap_none, rooms_inside_plot_5marla).

Usage:
    python -m app.scripts.validate_library
"""
from __future__ import annotations

import sys

from ..engine import check_plan
from ..library.retrieval import load_library

HARD_RULES = {"lda.rooms_do_not_overlap", "lda.rooms_inside_plot_5marla"}


def main() -> int:
    plans = load_library()
    if not plans:
        print("No library plans found (expected lib_*.json in plan_library/).")
        return 1

    print(f"Loaded {len(plans)} library plans.\n")
    header = f"{'FILE':<40}  {'FACING':<6}  {'BEDS':<4}  {'BATH':<4}  "\
             f"{'HARD':<4}  {'LEGAL*':<6}  NOTE"
    print(header)
    print("-" * len(header))

    any_hard_fail = False
    for lp in plans:
        report = check_plan(lp.plan)
        hard_fails = [
            f for f in report.legal
            if f.status == "fail" and f.rule_id in HARD_RULES
        ]
        hard_ok = "PASS" if not hard_fails else "FAIL"
        if hard_fails:
            any_hard_fail = True
        legal_star = "YES" if report.is_legally_compliant else "no"
        note = lp.plan.meta.brief.raw_text or ""
        print(
            f"{lp.path.name:<40}  {lp.features.facing:<6}  "
            f"{lp.features.bedrooms:<4}  {lp.features.bathrooms:<4}  "
            f"{hard_ok:<4}  {legal_star:<6}  {note[:40]}"
        )

    print("\n* 'LEGAL' counts only verified bylaw rules; the provisional "
          "setback rules fail everywhere these layouts fill the plot.\n")
    print("OK" if not any_hard_fail else "FAIL (one or more hard rules broken).")
    return 0 if not any_hard_fail else 1


if __name__ == "__main__":
    sys.exit(main())
