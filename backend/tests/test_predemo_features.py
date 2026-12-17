"""Pre-demo features: area schedule, PKR estimate, variants, share links, PDF."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.api import db as db_module
from app.api.main import app
from app.estimate import area_schedule, estimate_cost
from app.geometry.openings import place_default_openings
from app.geometry.walls import regenerate_walls
from app.library.retrieval import load_library
from app.rules.loader import load_rules


@pytest.fixture(scope="module")
def plan():
    p = load_library()[0].plan.model_copy(deep=True)
    p.walls = regenerate_walls(p)
    p.openings = place_default_openings(p)
    return p


@pytest.fixture
def client(tmp_path):
    db_module.init_engine(f"sqlite:///{tmp_path / 't.db'}")
    with TestClient(app) as c:
        yield c


def test_schedule_totals_and_limits_come_from_yaml(plan):
    s = area_schedule(plan)
    assert s.total_room_area_sqft == pytest.approx(sum(r.area_sqft for r in s.rows), abs=0.5)
    assert 0 < s.coverage_pct <= 100
    yaml_cov = next(r for r in load_rules() if r.check_type == "ground_coverage_max")
    assert s.coverage_limit.limit == float(yaml_cov.params["max_pct"])
    assert s.coverage_limit.provisional == (not yaml_cov.verified)
    assert all("'" in r.size_ft_in for r in s.rows)


def test_cost_scales_with_rate_and_tiers_order(plan):
    eco = estimate_cost(plan, "economy")
    std = estimate_cost(plan, "standard")
    pre = estimate_cost(plan, "premium")
    assert eco.total < std.total < pre.total
    custom = estimate_cost(plan, "standard", 6000)
    assert custom.rate_is_custom and custom.total == pytest.approx(custom.costed_area_sqft * 6000, abs=1)
    assert {m.key for m in std.materials} == {"bricks", "cement", "steel", "sand", "crush"}
    assert std.labour_total > 0


def test_estimate_endpoint(client, plan):
    r = client.post("/plans/estimate", json={"plan": json.loads(plan.model_dump_json()),
                                             "tier": "premium"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["cost"]["tier"] == "premium" and body["schedule"]["rows"]


def test_variants_are_three_distinct_and_scored(client, plan):
    r = client.post("/plans/variants", json={
        "brief": json.loads(plan.meta.brief.model_dump_json()),
        "plot": json.loads(plan.plot.model_dump_json()),
        "base_plan": json.loads(plan.model_dump_json()),
    })
    assert r.status_code == 200, r.text
    vs = r.json()["variants"]
    assert [v["key"] for v in vs] == ["A", "B", "C"]
    sigs = {json.dumps([rm["polygon"] for rm in v["plan"]["floors"][0]["rooms"]], sort_keys=True)
            for v in vs}
    assert len(sigs) == 3
    for v in vs:
        assert 0 <= v["score"]["total"] <= 100 and v["cost_standard_pkr"] > 0


def test_share_link_is_read_only_snapshot(client, plan):
    pj = json.loads(plan.model_dump_json())
    proj = client.post("/projects", json={"name": "Demo", "plan": pj}).json()
    s = client.post(f"/projects/{proj['id']}/share").json()
    assert s["path"] == f"/?share={s['token']}"
    # A later save must not change what the link shows.
    pj2 = json.loads(json.dumps(pj))
    pj2["floors"][0]["rooms"][0]["name"] = "Changed"
    client.put(f"/projects/{proj['id']}", json={"plan": pj2})
    got = client.get(f"/share/{s['token']}").json()
    assert got["read_only"] and got["version"] == 1
    assert got["plan"]["floors"][0]["rooms"][0]["name"] != "Changed"
    assert client.get("/share/nope").status_code == 404
    # The re-save made version 2, so sharing again pins a new snapshot.
    assert client.post(f"/projects/{proj['id']}/share").json()["version"] == 2


def test_pdf_has_new_pages(client, plan):
    r = client.post("/plans/export/pdf", json={"plan": json.loads(plan.model_dump_json()),
                                               "project_name": "T", "cost_tier": "economy"})
    assert r.status_code == 200
    assert r.content.count(b"/Type /Page") - r.content.count(b"/Type /Pages") >= 5


@pytest.mark.parametrize("name", ["Ahmed Residence — Johar Town", "احمد کا گھر"])
def test_pdf_export_survives_non_latin_project_names(client, plan, name):
    r = client.post("/plans/export/pdf", json={"plan": json.loads(plan.model_dump_json()),
                                               "project_name": name})
    assert r.status_code == 200, r.text
    assert "filename*=UTF-8''" in r.headers["content-disposition"]
