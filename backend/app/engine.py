"""Top-level entry point for running the rule engine against a plan.

Usage:
    from app.engine import check_plan
    report = check_plan(plan, authority="LDA", plot_size_marla=5)
"""
from __future__ import annotations

from pathlib import Path

from .checks.registry import run_check
from .geometry.walls import regenerate_walls
from .models.compliance import ComplianceReport, Finding, ReportSummary
from .models.plan import Plan
from .models.rule import RuleKind, Severity
from .rules.loader import load_rules, rule_applies


def check_plan(
    plan: Plan,
    authority: str = "LDA",
    plot_size_marla: float | None = None,
    rules_dir: Path | None = None,
) -> ComplianceReport:
    """Run every applicable rule and return a ComplianceReport.

    If `plot_size_marla` is None it is computed from `plan.plot` using the
    default marla size (225 sq ft).
    """
    if plot_size_marla is None:
        from .geometry.units import sq_ft_to_marla
        plot_size_marla = sq_ft_to_marla(plan.plot.width_ft * plan.plot.depth_ft)

    # Phase 10 perf: regenerate walls ONCE and share them across every
    # rule. Without this, `ensure_walls` fires `regenerate_walls` on
    # every check that touches the geometry (~27 times per /plans/check),
    # pushing the endpoint past the 300 ms budget.
    if not plan.walls:
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})

    rules = load_rules(rules_dir)
    all_findings: list[Finding] = []
    for rule in rules:
        if not rule_applies(rule, authority=authority, plot_size_marla=plot_size_marla):
            continue
        findings = run_check(rule, plan)
        all_findings.extend(findings)

    legal = [f for f in all_findings if f.kind == RuleKind.bylaw.value]
    reco = [f for f in all_findings if f.kind == RuleKind.advice.value]

    is_compliant = _is_compliant(legal, include_provisional=False)
    is_compliant_strict = _is_compliant(legal, include_provisional=True)

    return ComplianceReport(
        legal=legal,
        recommendations=reco,
        legal_summary=_summarise(legal),
        recommendations_summary=_summarise(reco),
        is_legally_compliant=is_compliant,
        is_legally_compliant_including_provisional=is_compliant_strict,
    )


def _summarise(findings: list[Finding]) -> ReportSummary:
    by_sev: dict[str, int] = {}
    passed = failed = na = provisional = 0
    for f in findings:
        if f.status == "pass":
            passed += 1
        elif f.status == "fail":
            failed += 1
            by_sev[f.severity] = by_sev.get(f.severity, 0) + 1
        else:
            na += 1
        if f.provisional:
            provisional += 1
    return ReportSummary(
        total=len(findings), passed=passed, failed=failed,
        not_applicable=na, by_severity=by_sev,
        provisional_findings=provisional,
    )


def _is_compliant(bylaw_findings: list[Finding], include_provisional: bool) -> bool:
    """True iff no applicable bylaw ERROR rule has failed."""
    for f in bylaw_findings:
        if f.status != "fail":
            continue
        if f.severity != Severity.error.value:
            continue
        if not include_provisional and f.provisional:
            continue
        return False
    return True
