"""Designer-node tests using MockLLM."""
from __future__ import annotations

import json

import pytest

from app.ai.designer import DesignerError, design_once
from app.ai.llm import MockLLM
from app.models.plan import Brief, Facing, Plot

PLOT = Plot(width_ft=25.0, depth_ft=45.0, facing=Facing.S)
BRIEF = Brief(bedrooms=2)


def _tiny_rooms_json(rooms):
    return json.dumps({"rooms": rooms})


class TestDesignOnce:
    def test_happy_path(self):
        rooms = [
            {"name": "Porch", "type": "car_porch", "x1": 0, "y1": 0, "x2": 10, "y2": 12},
            {"name": "Drawing", "type": "drawing_room", "x1": 10, "y1": 0, "x2": 25, "y2": 12},
            {"name": "Lobby", "type": "lobby", "x1": 0, "y1": 12, "x2": 10, "y2": 22},
            {"name": "Bed", "type": "bedroom", "x1": 10, "y1": 22, "x2": 25, "y2": 35},
            {"name": "Master", "type": "master_bedroom", "x1": 0, "y1": 22, "x2": 10, "y2": 35},
            {"name": "Kitchen", "type": "kitchen", "x1": 0, "y1": 35, "x2": 12, "y2": 45},
            {"name": "Bath", "type": "bathroom", "x1": 12, "y1": 35, "x2": 25, "y2": 45},
        ]
        mock = MockLLM(canned=[_tiny_rooms_json(rooms)])
        res = design_once(BRIEF, PLOT, mock, examples=[], round_index=1)
        assert res.retries == 0
        assert sum(len(f.rooms) for f in res.plan.floors) == 7
        assert res.plan.walls, "walls should be regenerated"

    def test_self_repair_after_schema_error(self):
        bad = json.dumps({"rooms": [
            {"name": "X", "type": "bedroom", "x1": 0, "y1": 0, "x2": 50, "y2": 50},
        ]})
        good_rooms = [
            {"name": "Bed", "type": "bedroom", "x1": 0, "y1": 0, "x2": 10, "y2": 10},
        ]
        mock = MockLLM(canned=[bad, _tiny_rooms_json(good_rooms)])
        res = design_once(BRIEF, PLOT, mock, examples=[], round_index=1)
        assert res.retries == 1
        assert len(mock.calls) == 2  # original + self-repair

    def test_fails_after_two_bad_responses(self):
        bad = json.dumps({"rooms": [
            {"name": "X", "type": "bedroom", "x1": 0, "y1": 0, "x2": 50, "y2": 50},
        ]})
        mock = MockLLM(canned=[bad, bad])
        with pytest.raises(DesignerError):
            design_once(BRIEF, PLOT, mock, examples=[], round_index=1)

    def test_rejects_overlapping_rooms_coord_check(self):
        rooms = [
            {"name": "A", "type": "bedroom", "x1": 0, "y1": 0, "x2": 10, "y2": 10},
            {"name": "B", "type": "bedroom", "x1": -5, "y1": 0, "x2": 5, "y2": 10},
        ]
        mock = MockLLM(canned=[_tiny_rooms_json(rooms), _tiny_rooms_json(rooms)])
        with pytest.raises(DesignerError):
            design_once(BRIEF, PLOT, mock, examples=[], round_index=1)
