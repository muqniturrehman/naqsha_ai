"""Pydantic schema for a single rule, loaded from YAML.

Rules are data: each YAML entry names a `check_type` registered in
`app.checks.registry`, plus params that the check reads.  Changing a
threshold or adding a new rule of an existing type requires only YAML.
"""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RuleKind(str, Enum):
    bylaw = "bylaw"      # legally enforceable
    advice = "advice"    # best practice / cultural convention


class Severity(str, Enum):
    error = "error"
    warning = "warning"
    info = "info"


class AppliesTo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    authority: str | None = None                # "LDA", "DHA", ...
    plot_size_marla: dict[str, float] | None = None  # {"min": 3, "max": 5}
    use: str | None = None                      # "residential"


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title: str
    kind: RuleKind
    applies_to: AppliesTo
    check_type: str
    params: dict[str, Any] = Field(default_factory=dict)
    unit: str | None = None
    source_document: str | None = None
    clause: str | None = None
    interpretation_note: str | None = None
    verified: bool = False                         # provisional until the team confirms
    severity: Severity = Severity.error
    fix_hint: str | None = None
