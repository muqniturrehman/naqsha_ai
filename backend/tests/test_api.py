"""FastAPI endpoint tests, using TestClient + MockLLM.

Covers the happy path for each endpoint, plus the shared error envelope
and the rate-limit guard on /plans/generate.
"""
from __future__ import annotations

import json
import time

import pytest
from fastapi.testclient import TestClient

from app.ai.llm import MockLLM
from app.ai.mock_responders import library_responder
from app.api import db as db_module
from app.api.deps import reset_llm_factory, set_llm_factory
from app.api.main import app
from app.api.rate_limit import reset_generate_limiter
from app.library.retrieval import load_library


@pytest.fixture(scope="module")
def library_plan_json():
    return json.loads(load_library()[0].plan.model_dump_json())


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Isolated SQLite file per test.
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("NAQSHA_DB_URL", f"sqlite:///{db_file}")
    db_module.init_engine(f"sqlite:///{db_file}")

    # Install the library-responder mock for every LLM call.
    set_llm_factory(lambda: MockLLM(responder=library_responder()))
    reset_generate_limiter()
    with TestClient(app) as c:
        yield c
    reset_llm_factory()


class TestHealth:
    def test_health_ok(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["llm_mode"] in {"mock", "real"}
        assert body["library_size"] >= 15


class TestBriefs:
    def test_parse_happy_path(self, client):
        r = client.post("/briefs/parse",
                        json={"text": "5 marla south 3 bedrooms with drawing room"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["brief"]["bedrooms"] == 3
        assert body["brief"]["needs_drawing_room"]

    def test_parse_empty_text_422(self, client):
        r = client.post("/briefs/parse", json={"text": ""})
        assert r.status_code == 422
        assert r.json()["error_code"] == "validation_error"


class TestCheck:
    def test_check_library_plan(self, client, library_plan_json):
        r = client.post("/plans/check", json={"plan": library_plan_json})
        assert r.status_code == 200
        body = r.json()
        assert "legal" in body["report"]
        assert body["report"]["is_legally_compliant"] in (True, False)

    def test_check_is_fast(self, client, library_plan_json):
        # Warm up (YAML rules, library load) then take 3 timings and keep the min.
        for _ in range(2):
            client.post("/plans/check", json={"plan": library_plan_json})
        timings_ms = []
        for _ in range(3):
            t0 = time.perf_counter()
            r = client.post("/plans/check", json={"plan": library_plan_json})
            timings_ms.append((time.perf_counter() - t0) * 1000)
            assert r.status_code == 200
        best = min(timings_ms)
        # Target 300 ms; allow 1000 ms for CI variance.
        assert best < 1000, f"check best-of-3 took {best:.1f} ms"

    def test_check_rejects_junk_plan(self, client):
        r = client.post("/plans/check", json={"plan": {"nope": True}})
        assert r.status_code == 422


class TestRegenerateWalls:
    def test_regen_replaces_walls(self, client, library_plan_json):
        plan = json.loads(json.dumps(library_plan_json))
        plan["walls"] = []
        plan["openings"] = []
        r = client.post("/plans/regenerate-walls",
                        json={"plan": plan, "place_openings": True})
        assert r.status_code == 200
        body = r.json()
        assert body["plan"]["walls"], "walls should be regenerated"
        assert body["plan"]["openings"], "openings should be placed"


class TestGenerate:
    def test_generate_returns_job_id(self, client):
        brief = {"bedrooms": 3, "bathrooms": 2,
                 "needs_drawing_room": True, "needs_car_porch": True}
        plot = {"width_ft": 25.0, "depth_ft": 45.0, "facing": "S"}
        r = client.post("/plans/generate", json={
            "brief": brief, "plot": plot, "max_rounds": 2,
        })
        assert r.status_code == 202, r.text
        body = r.json()
        assert "job_id" in body
        job_id = body["job_id"]

        # Poll job status until done.
        for _ in range(50):
            r2 = client.get(f"/jobs/{job_id}")
            assert r2.status_code == 200
            state = r2.json().get("state")
            if state == "done":
                break
            time.sleep(0.05)
        else:
            pytest.fail("job didn't finish within 2.5s")

        final = r2.json()
        assert final["state"] == "done"
        assert final["all_hard_passed"] in (True, False)
        assert final["plan"] is not None
        assert isinstance(final["log"], list) and final["log"]

    def test_rate_limit_triggers_after_window(self, client):
        payload = {
            "brief": {"bedrooms": 2},
            "plot": {"width_ft": 25.0, "depth_ft": 45.0, "facing": "S"},
            "max_rounds": 1,
        }
        statuses = [client.post("/plans/generate", json=payload).status_code
                    for _ in range(6)]
        # First 5 should pass (limiter = 5/60s); the 6th should trip.
        assert statuses[:5] == [202] * 5
        assert statuses[5] == 429
        body6 = client.post("/plans/generate", json=payload).json()
        assert body6["error_code"] == "rate_limited"

    def test_job_not_found(self, client):
        r = client.get("/jobs/no-such-job")
        assert r.status_code == 404
        assert r.json()["error_code"] == "job_not_found"


class TestLibraryEndpoints:
    def test_list(self, client):
        r = client.get("/library")
        assert r.status_code == 200
        items = r.json()
        assert len(items) >= 15
        for item in items:
            assert {"id", "facing", "bedrooms", "bathrooms"} <= set(item)

    def test_get_single(self, client):
        items = client.get("/library").json()
        pid = items[0]["id"]
        r = client.get(f"/library/{pid}")
        assert r.status_code == 200
        body = r.json()
        assert body["id"] == pid
        assert "plan" in body

    def test_missing_library_item(self, client):
        r = client.get("/library/does_not_exist")
        assert r.status_code == 404
        assert r.json()["error_code"] == "library_not_found"


class TestProjects:
    def test_create_and_fetch(self, client, library_plan_json):
        r = client.post("/projects", json={
            "name": "Demo project", "plan": library_plan_json,
            "brief_text": "5 marla, 3 bed",
        })
        assert r.status_code == 201, r.text
        pid = r.json()["id"]

        r2 = client.get(f"/projects/{pid}")
        assert r2.status_code == 200
        body = r2.json()
        assert body["name"] == "Demo project"
        assert body["latest_version"] == 1
        assert body["plan"] is not None

    def test_list(self, client, library_plan_json):
        client.post("/projects", json={"name": "A"})
        client.post("/projects", json={"name": "B", "plan": library_plan_json})
        r = client.get("/projects")
        assert r.status_code == 200
        names = [p["name"] for p in r.json()]
        assert "A" in names and "B" in names

    def test_update_pushes_new_version(self, client, library_plan_json):
        r = client.post("/projects", json={"name": "X"})
        pid = r.json()["id"]
        r2 = client.put(f"/projects/{pid}",
                        json={"plan": library_plan_json})
        assert r2.status_code == 200
        assert r2.json()["latest_version"] == 1  # first plan added
        r3 = client.put(f"/projects/{pid}",
                        json={"plan": library_plan_json})
        assert r3.json()["latest_version"] == 2

    def test_missing_project(self, client):
        r = client.get("/projects/99999")
        assert r.status_code == 404
        assert r.json()["error_code"] == "project_not_found"


class TestExport:
    def test_export_pdf_happy_path(self, client, library_plan_json):
        r = client.post("/plans/export/pdf", json={
            "plan": library_plan_json,
            "project_name": "Test Plan",
        })
        assert r.status_code == 200, r.text
        assert r.headers["content-type"] == "application/pdf"
        assert 'attachment; filename="Test_Plan.pdf"' in r.headers["content-disposition"]
        body = r.content
        assert body.startswith(b"%PDF-"), body[:20]
        # A real multi-page PDF is well over 10 KB — rules out a stub.
        assert len(body) > 20_000

    def test_export_pdf_with_snapshot(self, client, library_plan_json):
        # 1x1 transparent PNG, base64.
        png_b64 = (
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4"
            "2mNgAAIAAAUAAen63NgAAAAASUVORK5CYII="
        )
        r = client.post("/plans/export/pdf", json={
            "plan": library_plan_json,
            "project_name": "Snap",
            "snapshot_png_b64": "data:image/png;base64," + png_b64,
        })
        assert r.status_code == 200, r.text
        assert r.content.startswith(b"%PDF-")

    def test_export_dxf_501(self, client):
        r = client.post("/plans/export/dxf")
        assert r.status_code == 501
        assert r.json()["error_code"] == "not_implemented"


class TestOpenAPI:
    def test_openapi_renders(self, client):
        r = client.get("/openapi.json")
        assert r.status_code == 200
        spec = r.json()
        assert spec["info"]["title"] == "NaqshaAI Backend"
        paths = set(spec["paths"].keys())
        for required in ("/health", "/briefs/parse", "/plans/check",
                         "/plans/regenerate-walls", "/plans/generate",
                         "/jobs/{job_id}", "/library",
                         "/library/{plan_id}", "/projects"):
            assert required in paths, f"{required} missing from OpenAPI"

    def test_docs_page_loads(self, client):
        r = client.get("/docs")
        assert r.status_code == 200
        assert b"swagger-ui" in r.content.lower()
