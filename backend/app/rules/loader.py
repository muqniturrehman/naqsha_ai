"""Read and validate the YAML rule files in /rules.

Loading is strict: a malformed rule file fails loudly at startup with a
clear error that names the file, the rule index and the Pydantic issue.

Phase 10: per-directory result is memoised. The YAML files are small
and never change at runtime; re-parsing them on every /plans/check
request was the dominant cost in the <300 ms budget.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import ValidationError

from ..models.rule import Rule

# /rules at repo root. loader.py is at backend/app/rules/loader.py.
#   parents[0] = app/rules, [1] = app, [2] = backend, [3] = repo root
_DEFAULT_RULES_DIR = Path(__file__).resolve().parents[3] / "rules"


class RuleFileError(Exception):
    """Raised when a rule file cannot be parsed or validated."""


def load_rules(rules_dir: Path | None = None) -> list[Rule]:
    """Load every ``*.yaml`` file in `rules_dir` and return a flat Rule list.

    Each top-level entry in a file must be one rule.  IDs must be unique
    across all files; a duplicate raises RuleFileError.

    Results are cached by resolved directory path (see `_load_cached`).
    Call `clear_rules_cache()` in tests that rewrite YAML files.
    """
    directory = rules_dir if rules_dir is not None else _DEFAULT_RULES_DIR
    return list(_load_cached(directory.resolve()))


def clear_rules_cache() -> None:
    _load_cached.cache_clear()


@lru_cache(maxsize=8)
def _load_cached(directory: Path) -> tuple[Rule, ...]:
    return tuple(_load_impl(directory))


def _load_impl(directory: Path) -> list[Rule]:
    if not directory.is_dir():
        raise RuleFileError(f"rules directory not found: {directory}")

    rules: list[Rule] = []
    seen: dict[str, Path] = {}

    for path in sorted(directory.glob("*.yaml")):
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            raise RuleFileError(f"{path.name}: YAML parse error: {e}") from e

        if raw is None:
            continue  # empty file
        if not isinstance(raw, list):
            raise RuleFileError(
                f"{path.name}: top level must be a list of rules, got {type(raw).__name__}"
            )

        for i, entry in enumerate(raw):
            if not isinstance(entry, dict):
                raise RuleFileError(
                    f"{path.name}[{i}]: rule must be a mapping, got {type(entry).__name__}"
                )
            try:
                rule = Rule.model_validate(entry)
            except ValidationError as e:
                raise RuleFileError(
                    f"{path.name}[{i}] (id={entry.get('id', '?')}): {e}"
                ) from e

            if rule.id in seen:
                raise RuleFileError(
                    f"{path.name}[{i}]: duplicate rule id '{rule.id}' "
                    f"(also defined in {seen[rule.id].name})"
                )
            seen[rule.id] = path
            rules.append(rule)

    return rules


def rule_applies(
    rule: Rule,
    authority: str | None = "LDA",
    plot_size_marla: float | None = None,
) -> bool:
    """Match a rule's `applies_to` filter against the current context."""
    at = rule.applies_to
    if at.authority is not None and authority is not None and at.authority != authority:
        return False
    if at.plot_size_marla is not None and plot_size_marla is not None:
        lo = at.plot_size_marla.get("min", float("-inf"))
        hi = at.plot_size_marla.get("max", float("inf"))
        if not (lo <= plot_size_marla <= hi):
            return False
    return True
