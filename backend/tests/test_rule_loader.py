"""Tests for the rule YAML loader."""
from __future__ import annotations

from pathlib import Path

import pytest

from app.rules.loader import RuleFileError, load_rules, rule_applies

REPO_RULES_DIR = Path(__file__).resolve().parents[2] / "rules"


class TestLoadRealRules:
    def test_loads_bundled_rules(self):
        rules = load_rules(REPO_RULES_DIR)
        assert len(rules) > 20, "expected both lda_5marla.yaml and advice_pk_home.yaml to load"

    def test_every_rule_has_unique_id(self):
        rules = load_rules(REPO_RULES_DIR)
        ids = [r.id for r in rules]
        assert len(ids) == len(set(ids))

    def test_every_rule_check_type_is_registered(self):
        from app.checks.registry import known_check_types
        rules = load_rules(REPO_RULES_DIR)
        known = known_check_types()
        for r in rules:
            assert r.check_type in known, (
                f"rule {r.id} uses unknown check_type {r.check_type!r}"
            )


class TestMalformedYaml:
    def test_missing_dir_raises(self, tmp_path: Path):
        with pytest.raises(RuleFileError, match="rules directory not found"):
            load_rules(tmp_path / "nowhere")

    def test_top_level_must_be_list(self, tmp_path: Path):
        (tmp_path / "bad.yaml").write_text("foo: bar\n", encoding="utf-8")
        with pytest.raises(RuleFileError, match="top level must be a list"):
            load_rules(tmp_path)

    def test_rule_must_be_mapping(self, tmp_path: Path):
        (tmp_path / "bad.yaml").write_text("- just-a-string\n", encoding="utf-8")
        with pytest.raises(RuleFileError, match="rule must be a mapping"):
            load_rules(tmp_path)

    def test_unknown_field_rejected(self, tmp_path: Path):
        # `extra="forbid"` on Rule means unknown fields fail validation.
        (tmp_path / "bad.yaml").write_text(
            "- id: x.bad\n"
            "  title: Bad\n"
            "  kind: advice\n"
            "  applies_to: {}\n"
            "  check_type: overlap_none\n"
            "  made_up_field: 42\n",
            encoding="utf-8",
        )
        with pytest.raises(RuleFileError, match="made_up_field"):
            load_rules(tmp_path)

    def test_duplicate_id_rejected(self, tmp_path: Path):
        yaml = (
            "- id: dup\n"
            "  title: A\n"
            "  kind: advice\n"
            "  applies_to: {}\n"
            "  check_type: overlap_none\n"
            "- id: dup\n"
            "  title: B\n"
            "  kind: advice\n"
            "  applies_to: {}\n"
            "  check_type: overlap_none\n"
        )
        (tmp_path / "dup.yaml").write_text(yaml, encoding="utf-8")
        with pytest.raises(RuleFileError, match="duplicate rule id"):
            load_rules(tmp_path)

    def test_bad_yaml_syntax(self, tmp_path: Path):
        (tmp_path / "broken.yaml").write_text("- : : :\n", encoding="utf-8")
        with pytest.raises(RuleFileError, match="YAML parse error"):
            load_rules(tmp_path)


class TestAppliesTo:
    def _mk(self, **kw):
        from app.models.rule import AppliesTo, Rule, RuleKind
        return Rule(
            id="x", title="x", kind=RuleKind.advice,
            applies_to=AppliesTo(**kw), check_type="overlap_none",
        )

    def test_authority_match(self):
        r = self._mk(authority="LDA")
        assert rule_applies(r, authority="LDA") is True
        assert rule_applies(r, authority="DHA") is False

    def test_no_authority_filter_matches_all(self):
        r = self._mk()
        assert rule_applies(r, authority="LDA") is True
        assert rule_applies(r, authority="anything") is True

    def test_plot_size_range(self):
        r = self._mk(plot_size_marla={"min": 3, "max": 5})
        assert rule_applies(r, plot_size_marla=5) is True
        assert rule_applies(r, plot_size_marla=3) is True
        assert rule_applies(r, plot_size_marla=2.9) is False
        assert rule_applies(r, plot_size_marla=5.1) is False
