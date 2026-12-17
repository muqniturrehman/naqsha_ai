"""End-to-end loop tests using the library-responder MockLLM."""
from __future__ import annotations

import json

from app.ai.llm import MockLLM
from app.ai.loop import run_loop
from app.ai.mock_responders import library_responder
from app.models.plan import Brief, Facing, Plot


def _plot(f=Facing.S) -> Plot:
    return Plot(width_ft=25.0, depth_ft=45.0, facing=f)


class TestRunLoop:
    def test_mock_library_succeeds_in_one_round(self):
        brief = Brief(bedrooms=3, bathrooms=2,
                      needs_drawing_room=True, needs_car_porch=True)
        mock = MockLLM(responder=library_responder(brief, _plot()))
        result = run_loop(brief, _plot(), llm=mock, max_rounds=3)
        assert result.all_hard_passed
        assert result.rounds == 1
        assert result.score.total >= 60.0

    def test_fallback_on_persistent_llm_error(self):
        # Mock that always raises -> loop should fall back after 2 errors.
        bad = MockLLM(canned=[])  # no responses, every call raises
        brief = Brief(bedrooms=3, bathrooms=2)
        result = run_loop(brief, _plot(), llm=bad, max_rounds=5)
        assert result.used_fallback
        assert result.all_hard_passed

    def test_fallback_on_schema_errors(self):
        """LLM returns valid JSON but non-matching schema. Loop converges
        via retry OR falls back."""
        bad_json = json.dumps({"rooms": [
            {"name": "x", "type": "bedroom",
             "x1": 0, "y1": 0, "x2": 500, "y2": 500},  # outside plot
        ]})
        responses = [bad_json] * 20
        mock = MockLLM(canned=responses)
        brief = Brief(bedrooms=3)
        result = run_loop(brief, _plot(), llm=mock, max_rounds=3)
        assert result.used_fallback
        assert result.plan is not None

    def test_log_entries_are_human_readable(self):
        brief = Brief(bedrooms=3)
        mock = MockLLM(responder=library_responder(brief, _plot()))
        result = run_loop(brief, _plot(), llm=mock, max_rounds=2)
        assert result.log
        assert any(e.kind == "design" for e in result.log)
        assert any(e.kind == "check" for e in result.log)
        for entry in result.log:
            assert f"Round {entry.round}" in entry.message or entry.kind in {
                "fallback", "error", "stop",
            }
