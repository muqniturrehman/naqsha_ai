"""Compliance report returned by the rule engine."""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FindingStatus(str, Enum):
    passed = "pass"
    failed = "fail"
    not_applicable = "not_applicable"


class Finding(BaseModel):
    """Result of running one rule against one plan.

    `provisional` mirrors `rule.verified == False`: a provisional finding
    is shown by the UI with a warning badge regardless of pass/fail.
    `affected` keeps the sets of plan-element ids that the finding is
    about, keyed by the element kind.
    """
    model_config = ConfigDict(extra="forbid")

    rule_id: str
    rule_title: str
    kind: str                                      # "bylaw" | "advice"
    severity: str                                  # "error" | "warning" | "info"
    status: str                                    # FindingStatus value
    provisional: bool                              # True if the rule is unverified

    measured: Any | None = None                 # measured value (number or str)
    limit: Any | None = None                    # threshold the rule compared to
    unit: str | None = None

    affected: dict[str, list[str]] = Field(default_factory=dict)
    # e.g. {"room_ids": ["..."], "wall_ids": ["..."]}

    message: str
    fix_hint: str | None = None
    clause: str | None = None


class ReportSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    total: int = 0
    passed: int = 0
    failed: int = 0
    not_applicable: int = 0
    by_severity: dict[str, int] = Field(default_factory=dict)   # severity -> fail count
    provisional_findings: int = 0


class ComplianceReport(BaseModel):
    """Full report; findings are split by rule.kind."""
    model_config = ConfigDict(extra="forbid")

    legal: list[Finding] = Field(default_factory=list)            # kind == bylaw
    recommendations: list[Finding] = Field(default_factory=list)  # kind == advice

    legal_summary: ReportSummary
    recommendations_summary: ReportSummary

    # Only verified, applicable bylaw rules with severity "error" are counted here.
    is_legally_compliant: bool

    # Includes provisional (verified: false) bylaw errors too — strict reading.
    is_legally_compliant_including_provisional: bool

    def text_summary(self) -> str:
        """One-screen plain-text summary for CLI use."""
        return _text_summary(self)


def _text_summary(r: ComplianceReport) -> str:
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("NaqshaAI — Compliance Report")
    lines.append("=" * 72)
    lines.append("")
    lines.append(
        f"Legally compliant (verified rules only):     "
        f"{'YES' if r.is_legally_compliant else 'NO'}"
    )
    lines.append(
        f"Compliant including provisional LDA rules:   "
        f"{'YES' if r.is_legally_compliant_including_provisional else 'NO'}"
    )
    lines.append("")

    for title, group, summary in (
        ("LEGAL (bylaw)", r.legal, r.legal_summary),
        ("RECOMMENDATIONS (advice)", r.recommendations, r.recommendations_summary),
    ):
        lines.append("-" * 72)
        lines.append(
            f"{title}:  {summary.passed}/{summary.total} pass, "
            f"{summary.failed} fail, {summary.not_applicable} n/a, "
            f"{summary.provisional_findings} provisional"
        )
        lines.append("-" * 72)
        if not group:
            lines.append("  (none)")
            continue
        for f in group:
            tag = f.status.upper().ljust(4)
            prov = " [PROVISIONAL]" if f.provisional else ""
            sev = f"[{f.severity}]".ljust(10)
            lines.append(f"  {tag} {sev} {f.rule_id}{prov}")
            lines.append(f"       {f.message}")
            if f.status == "fail" and f.fix_hint:
                lines.append(f"       fix: {f.fix_hint}")
        lines.append("")
    return "\n".join(lines)
