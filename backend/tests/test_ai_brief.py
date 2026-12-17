"""Brief parser tests using the MockLLM."""
from __future__ import annotations

import json

import pytest

from app.ai.brief import parse_brief
from app.ai.llm import MockLLM


class TestParseBrief:
    def test_well_formed_response(self):
        mock = MockLLM(canned=[json.dumps({
            "bedrooms": 3, "bathrooms": 3, "attached_baths": 1,
            "needs_drawing_room": True, "needs_car_porch": True,
        })])
        result = parse_brief("5 marla south 3 bed with drawing room", mock)
        assert result.brief.bedrooms == 3
        assert result.brief.needs_drawing_room
        assert "5 marla" in result.brief.raw_text
        assert result.missing_fields == []

    def test_missing_fields_flagged(self):
        mock = MockLLM(canned=[json.dumps({
            "needs_drawing_room": True,
            "missing_fields": ["bedrooms"],
        })])
        result = parse_brief("something vague", mock)
        assert "bedrooms" in result.missing_fields

    def test_json_in_code_fence(self):
        mock = MockLLM(canned=[
            "Here is the parsed brief:\n```json\n"
            "{\"bedrooms\": 2, \"needs_drawing_room\": true}\n```\nDone."
        ])
        result = parse_brief("5 marla, 2 bed", mock)
        assert result.brief.bedrooms == 2

    def test_rejects_invalid_schema(self):
        mock = MockLLM(canned=[json.dumps({
            "bedrooms": "three",  # type error — Brief wants int
        })])
        with pytest.raises(ValueError, match="schema"):
            parse_brief("5 marla 3 bed", mock)

    def test_empty_text_returns_missing(self):
        mock = MockLLM()  # no canned — would raise if called
        result = parse_brief("", mock)
        assert "bedrooms" in result.missing_fields
        assert mock.calls == []  # LLM never consulted for empty input

    def test_infers_bedrooms_missing_from_text(self):
        # LLM emits no bedrooms, text doesn't mention them: add to missing.
        mock = MockLLM(canned=[json.dumps({
            "needs_drawing_room": True,
        })])
        result = parse_brief("just a house", mock)
        assert "bedrooms" in result.missing_fields
