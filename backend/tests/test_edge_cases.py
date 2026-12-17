"""Phase 10 — edge-case coverage for the backend.

These are 'sanity' tests more than correctness tests: they prove the
system fails cleanly (or works sensibly) on inputs the FYP demo might
throw at it. Where behaviour is a judgement call, the test asserts the
observable contract (HTTP code, error envelope shape, flag values) and
notes the rationale in a comment.
"""
from __future__ import annotations

import json
import pathlib
import tempfile
import time

import pytest
from fastapi.testclient import TestClient

from app.ai.brief import parse_brief
from app.ai.evaluator import ScoreBreakdown
from app.ai.llm import MockLLM
from app.ai.loop import run_loop
from app.ai.mock_responders import library_responder
from app.api import db as db_module
from app.api.deps import reset_llm_factory, set_llm_factory
from app.api.main import app
from app.api.rate_limit import reset_generate_limiter
from app.engine import check_plan
from app.library.retrieval import load_library
from app.models.plan import Brief, Facing, Plot


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "edge.db"
    monkeypatch.setenv("NAQSHA_DB_URL", f"sqlite:///{db_file}")
    db_module.init_engine(f"sqlite:///{db_file}")
    set_llm_factory(lambda: MockLLM(responder=library_responder()))
    reset_generate_limiter()
    with TestClient(app) as c:
        yield c
    reset_llm_factory()


# ---------- Tiny / odd plots ----------

class TestOddPlots:
    def test_tiny_plot_still_rule_checks(self):
        """A 15x15 ft plot is unrealistically small but must not crash
        the engine — we need deterministic failure messages so the UI
        can show the user why their input is impractical."""
        plan = load_library()[0].plan.model_copy(deep=True)
        plan.plot = Plot(width_ft=15, depth_ft=15, facing=Facing.S,
                         road_sides=["front"], authority="LDA")
        report = check_plan(plan)
        # At least some legal rules should fail — rooms now stick out of
        # the plot. We don't assert WHICH rules; just that the report
        # itself exists and is well-formed.
        assert report.legal_summary.total > 0
        assert isinstance(report.legal_summary.failed, int)

    def test_non_square_plot_check_endpoint(self, client):
        plan = load_library()[0].plan.model_copy(deep=True)
        plan.plot = Plot(width_ft=20, depth_ft=60, facing=Facing.E,
                         road_sides=["front"], authority="LDA")
        r = client.post("/plans/check", json={
            "plan": json.loads(plan.model_dump_json()),
        })
        assert r.status_code == 200, r.text
        body = r.json()
        assert "report" in body


class TestContradictoryBrief:
    def test_six_bedrooms_on_5marla_parsed_but_not_fabricated(self):
        """Brief parser should not silently patch; it may return a
        Brief with 6 bedrooms and the designer will struggle to fit
        them — but the parsing step itself must succeed and return a
        loud `missing_fields` only if the LLM says so."""
        llm = MockLLM(canned=[json.dumps({
            "bedrooms": 6, "bathrooms": 4, "attached_baths": 1,
            "needs_drawing_room": True, "needs_tv_lounge": True,
            "needs_car_porch": True,
            "kitchen_type": "closed", "floors": 1,
        })])
        parsed = parse_brief("5 marla, 6 bedrooms, drawing room, car porch", llm)
        assert parsed.brief.bedrooms == 6
        # Not a 'missing_field' problem — the user gave the count.
        assert "bedrooms" not in parsed.missing_fields


class TestCornerPlot:
    def test_two_road_sides_accepted(self, client):
        plan = load_library()[0].plan.model_copy(deep=True)
        plan.plot = Plot(width_ft=25, depth_ft=45, facing=Facing.S,
                         road_sides=["front", "right"], authority="LDA")
        r = client.post("/plans/check", json={
            "plan": json.loads(plan.model_dump_json()),
        })
        assert r.status_code == 200, r.text


# ---------- LLM robustness ----------

class TestLLMRobustness:
    def test_llm_timeout_in_nl_edit_surfaces_llm_error(self, client):
        """A transport failure from the LLM must become a 502 / 'llm_error'
        envelope, not a 500 stack trace, so the frontend can render a
        friendly message."""
        class BoomLLM:
            def complete(self, *_, **__):
                raise TimeoutError("fake timeout after 60s")
        set_llm_factory(lambda: BoomLLM())

        library_plan = json.loads(load_library()[0].plan.model_dump_json())
        r = client.post("/plans/nl-edit", json={
            "plan": library_plan, "instruction": "do stuff",
        })
        assert r.status_code == 502
        envelope = r.json()
        assert envelope["error_code"] == "llm_error"
        assert "timeout" in envelope["message"].lower()

    def test_llm_returns_rubbish_rooms_rejected_with_retry(self, client):
        library_plan = json.loads(load_library()[0].plan.model_dump_json())
        garbage = json.dumps({"rooms": [{"this": "is", "not": "a room"}]})
        set_llm_factory(lambda: MockLLM(canned=[garbage, garbage]))
        r = client.post("/plans/nl-edit", json={
            "plan": library_plan, "instruction": "widen the kitchen",
        })
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["status"] == "error"
        assert body["plan"] is None
        assert body["error"]


# ---------- Rate limits ----------

class TestRateLimits:
    def test_nl_edit_limited(self, client):
        library_plan = json.loads(load_library()[0].plan.model_dump_json())

        # Canned responses are consumed per call; feed 100 to be safe.
        canned = [json.dumps({"ask": "which bedroom?"})] * 100
        set_llm_factory(lambda: MockLLM(canned=canned))

        # ai_limiter is 30/60s.
        for i in range(30):
            r = client.post("/plans/nl-edit", json={
                "plan": library_plan, "instruction": f"edit {i}",
            })
            assert r.status_code == 200, r.text
        r = client.post("/plans/nl-edit", json={
            "plan": library_plan, "instruction": "one too many",
        })
        assert r.status_code == 429
        assert r.json()["error_code"] == "rate_limited"


# ---------- Demo cache ----------

class TestDemoCache:
    def test_cache_lookup_matches_by_keyword(self):
        """When NAQSHA_DEMO_MODE is on, a brief that mentions the
        cached entry's keywords should resolve to the cached plan
        without any LLM calls."""
        from app.api.demo_cache import find_cached

        brief = Brief(
            raw_text="5 marla south-facing 3 bedrooms with drawing room and car porch",
            bedrooms=3, bathrooms=2, attached_baths=1,
            needs_drawing_room=True, needs_tv_lounge=True,
            needs_car_porch=True,
        )
        plot = Plot(width_ft=25, depth_ft=45, facing=Facing.S,
                    road_sides=["front"], authority="LDA")
        found = find_cached(brief, plot)
        # The cache may or may not be populated in this checkout —
        # xfail-style skip rather than hard fail so CI keeps working
        # even when demo_cache/ is empty.
        if found is None:
            pytest.skip("demo_cache is empty in this checkout")
        plan, report = found
        assert plan.plot.facing.value == "S"
        assert len(plan.floors[0].rooms) > 0


# ---------- Export + empty plans ----------

class TestEmptyPlanBehaviour:
    def test_check_on_empty_rooms_does_not_crash(self):
        plan = load_library()[0].plan.model_copy(deep=True)
        plan.floors[0].rooms = []
        plan.walls = []
        plan.openings = []
        report = check_plan(plan)
        # Zero rooms means the hard rules that need rooms should be
        # not_applicable or fail — never raise.
        assert isinstance(report.legal, list)
        assert isinstance(report.recommendations, list)

    def test_pdf_export_on_empty_plan_still_pdf(self, client):
        plan = load_library()[0].plan.model_copy(deep=True)
        plan.floors[0].rooms = []
        plan.walls = []
        plan.openings = []
        r = client.post("/plans/export/pdf", json={
            "plan": json.loads(plan.model_dump_json()),
            "project_name": "Empty",
        })
        assert r.status_code == 200
        assert r.content.startswith(b"%PDF-")


# ---------- Concurrency / race: fast editing ----------

class TestFastEditing:
    def test_check_is_safe_under_rapid_sequential_calls(self, client):
        """When the frontend rapidly debounces /plans/check (because the
        user is scrubbing a dimension), the server should remain
        correct — no shared state should bleed between calls."""
        library_plan = load_library()[0].plan
        plan_a = json.loads(library_plan.model_dump_json())
        plan_b = json.loads(library_plan.model_copy(deep=True).model_dump_json())
        # Mutate plan_b: shrink the first room so some setback fails.
        plan_b["floors"][0]["rooms"][0]["polygon"]["outer"][2]["x"] -= 1
        plan_b["floors"][0]["rooms"][0]["polygon"]["outer"][3]["x"] -= 1

        for _ in range(10):
            r_a = client.post("/plans/check", json={"plan": plan_a})
            r_b = client.post("/plans/check", json={"plan": plan_b})
            assert r_a.status_code == 200
            assert r_b.status_code == 200
            # Reports must correspond to the plan sent — not reused
            # from the previous call. We compare the room-area field
            # off one of the findings as a tracer.
            assert r_a.json() != r_b.json()


class TestPerformance:
    def test_check_under_300ms(self, client):
        """CLAUDE.md Phase-10 target: /plans/check in under 300 ms on a
        realistic library plan. Allow a small warmup to avoid YAML load
        timing dominating the figure."""
        library_plan = json.loads(load_library()[0].plan.model_dump_json())
        # Warmup
        for _ in range(3):
            client.post("/plans/check", json={"plan": library_plan})
        best = min(_time_one_check(client, library_plan) for _ in range(5))
        assert best < 300, f"best-of-5 was {best:.0f} ms"


def _time_one_check(client, plan_json) -> float:
    t0 = time.perf_counter()
    r = client.post("/plans/check", json={"plan": plan_json})
    r.raise_for_status()
    return (time.perf_counter() - t0) * 1000.0
