# 03 — Architecture

## 1. Folder structure

```
naqsa-ai/
├─ CLAUDE.md
├─ README.md
├─ .env.example
├─ docs/
│  ├─ 00_understanding.md
│  ├─ 01_data_model.md
│  ├─ 02_rules.md
│  ├─ 03_architecture.md
│  ├─ 04_risks_and_questions.md
│  └─ decisions.md
│
├─ backend/
│  ├─ pyproject.toml
│  ├─ app/
│  │  ├─ main.py                 # FastAPI entry
│  │  ├─ config.py               # env-driven settings
│  │  ├─ deps.py                 # DI: db session, llm client, rule registry
│  │  ├─ api/
│  │  │  ├─ health.py
│  │  │  ├─ generate.py          # POST /generate, GET /jobs/{id}/stream
│  │  │  ├─ check.py             # POST /check
│  │  │  ├─ edit.py              # POST /edit (natural-language)
│  │  │  ├─ library.py           # GET  /library
│  │  │  └─ export.py            # POST /export/pdf
│  │  ├─ models/
│  │  │  ├─ plan.py              # Pydantic Plan (see 01_data_model.md)
│  │  │  ├─ brief.py
│  │  │  ├─ check_result.py
│  │  │  └─ job.py
│  │  ├─ db/
│  │  │  ├─ base.py              # SQLAlchemy base + engine
│  │  │  ├─ tables.py            # jobs, plans, briefs
│  │  │  └─ migrations/          # alembic (later)
│  │  ├─ llm/
│  │  │  ├─ client.py            # OpenAI-compatible async client
│  │  │  ├─ prompts/
│  │  │  │  ├─ system_planner.md
│  │  │  │  ├─ system_editor.md
│  │  │  │  └─ system_explainer.md
│  │  │  └─ schemas.py           # LLM request/response pydantic
│  │  ├─ loop/
│  │  │  ├─ graph.py             # LangGraph state machine
│  │  │  ├─ nodes.py             # draft, check, revise, finalize
│  │  │  └─ state.py             # LoopState dataclass
│  │  ├─ geometry/
│  │  │  ├─ units.py             # ft ↔ ft-in ↔ marla (SINGLE source)
│  │  │  ├─ walls.py             # regenerate walls from rooms
│  │  │  ├─ topology.py          # adjacency graph, door graph, reachability
│  │  │  └─ shapes.py            # thicken, buildable area, etc.
│  │  ├─ checks/
│  │  │  ├─ registry.py          # name -> callable
│  │  │  ├─ setback.py
│  │  │  ├─ coverage.py
│  │  │  ├─ rooms.py
│  │  │  ├─ openings.py
│  │  │  ├─ circulation.py
│  │  │  └─ parking.py
│  │  ├─ rules/
│  │  │  └─ loader.py            # reads /rules/*.yaml -> Rule objects
│  │  ├─ library/
│  │  │  └─ loader.py            # reads /plan_library/*.json
│  │  ├─ export/
│  │  │  └─ pdf.py               # reportlab, with "Pre-design aid" stamp
│  │  └─ util/
│  │     └─ ids.py, errors.py, sse.py
│  └─ tests/
│     ├─ test_units.py
│     ├─ test_walls.py
│     ├─ test_checks_setback.py
│     └─ ...
│
├─ frontend/
│  ├─ package.json
│  ├─ vite.config.ts
│  ├─ index.html
│  └─ src/
│     ├─ main.tsx
│     ├─ App.tsx
│     ├─ api/            # fetch wrappers + SSE
│     ├─ state/
│     │  └─ planStore.ts     # Zustand: plan, selection, undo
│     ├─ units.ts            # mirrors backend/geometry/units.py
│     ├─ components/
│     │  ├─ BriefForm.tsx
│     │  ├─ ChatStrip.tsx
│     │  ├─ Canvas2D/        # react-konva
│     │  ├─ Scene3D/         # react-three-fiber + drei
│     │  ├─ Inspector/
│     │  ├─ ReportPanel/     # bylaw vs advice tabs
│     │  └─ Palette/
│     └─ types/
│        └─ plan.ts          # mirrors Pydantic Plan (generated later)
│
├─ rules/
│  ├─ lda_5marla.yaml
│  └─ advice_common.yaml
│
├─ plan_library/
│  ├─ 5m_3bed_south.json
│  ├─ 5m_3bed_east.json
│  └─ ...
│
└─ tests/
   └─ briefs/
      ├─ 5m_3bed_attached.txt
      └─ expected_notes.md
```

## 2. Backend modules — responsibilities

- **`api/`** — FastAPI routers only. No logic beyond request/response shaping and calling a service.
- **`models/`** — Pydantic v2 types. No side effects. Shared by API and loop.
- **`llm/`** — one async OpenAI-compatible client reading `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL` from env. Emits structured JSON; `response_format: json_schema` if the provider supports it, otherwise a JSON schema is re-parsed and validated by Pydantic. No retries on schema failure: the validation error is sent back to the LLM once per round as the "repair hint".
- **`loop/`** — LangGraph state machine (see mermaid below). Pure: takes a `Brief`, returns a `Plan` + `CheckReport` + `history`.
- **`geometry/`** — pure functions on Pydantic objects. `walls.py` is the regenerator described in 01. `units.py` is **the only** place feet↔inches↔marla conversion is written; `frontend/src/units.ts` is a direct mirror and has a test that compares against a JSON fixture produced by the backend.
- **`checks/`** — one file per check family. Each check function has signature `(plan: Plan, params: dict) -> list[Finding]`. A `Finding` has `rule_id`, `passed`, `measured`, `limit`, `where` (room/wall IDs), `message`, `fix_hint`.
- **`rules/loader.py`** — loads YAML, validates against a Rule schema, groups by `applies_to`, and exposes `run_all(plan) -> CheckReport`.
- **`library/`** — small bank of hand-made `Plan` JSONs used as LLM few-shots and as fallback when the LLM is down.
- **`export/pdf.py`** — reportlab; always stamps "Pre-design aid — not an approved drawing" top and bottom.
- **`db/`** — SQLite via SQLAlchemy 2.0 with declarative types. Tables: `jobs(id, state, created_at, brief_json, final_plan_json, history_json)`, `plans(id, version, plan_json)`, `briefs(id, raw_text, parsed_json)`. Written so PostgreSQL requires only changing the URL.

## 3. REST API

All requests/responses JSON. All times ISO-8601 UTC. All IDs UUIDv4.

### `GET /health`

```jsonc
// 200
{ "status": "ok", "version": "0.1.0", "llm_reachable": true }
```

### `POST /generate` — start a generation job

```jsonc
// request
{
  "brief": {
    "raw_text": "5 marla, 3 bed attached, drawing room near gate",
    "bedrooms": 3, "bathrooms": 3,
    "needs_drawing_room": true, "needs_tv_lounge": true,
    "needs_car_porch": true, "needs_servant_quarter": false,
    "floors": 1,
    "extras": {}
  },
  "plot": {
    "width_ft": 25.0, "depth_ft": 45.0,
    "facing": "S", "road_sides": ["front"],
    "society": null
  }
}
// 202
{ "job_id": "e5f4...", "stream_url": "/jobs/e5f4.../stream" }
```

### `GET /jobs/{id}/stream` — **SSE** (chosen)

```
event: round
data: {"round": 1, "state": "drafting"}

event: round
data: {"round": 1, "state": "checking", "passed": 14, "failed": 6}

event: done
data: {"plan": { ... }, "report": { ... }, "rounds": 4}
```

**Why SSE over polling**: the loop is server-driven and emits 10–30 events over ~90 s. SSE is one open connection, trivial on FastAPI (`StreamingResponse` with a text/event-stream generator), and the frontend reads it with the browser's native `EventSource`. Polling would either lag the UI or hammer the server. WebSockets are overkill (we never push from the client during generation). A `GET /jobs/{id}` poll endpoint is still exposed as a fallback for reconnects.

### `POST /check` — run the checker against a plan the client already has

```jsonc
// request
{ "plan": { ... } }
// 200
{
  "report": {
    "bylaw":  [ { "rule_id": "lda.front_setback_min_5marla",
                  "passed": false, "measured": 3.5, "limit": 5.0,
                  "unit": "ft", "severity": "error",
                  "where": {"room_ids": ["..."]},
                  "message": "Front setback is 3'-6\", needs 5'-0\".",
                  "fix_hint": "Shift front rooms 1'-6\" back.",
                  "verified": false } ],
    "advice": [ ... ],
    "summary": { "bylaw_pass": 8, "bylaw_fail": 2,
                 "advice_pass": 9, "advice_fail": 3 }
  }
}
```

### `POST /edit` — natural-language edit

```jsonc
// request
{ "plan": {...}, "instruction": "make the drawing room a little bigger and move the car porch to the right side" }
// 200
{
  "plan": { ... },                 // new plan with meta.version incremented
  "patch_summary": [
    "Enlarged drawing_room (R3) by +18 sq ft",
    "Moved car_porch (R7) from left to right side of front"
  ],
  "report": { ... }                // same shape as /check
}
```

The server does the edit by sending the current plan + instruction to the LLM with the editor prompt, validates the returned plan, re-runs the checker, and returns both.

### `POST /export/pdf`

```jsonc
// request
{ "plan_id": "..." }   // or { "plan": {...} } for ephemeral plans
// 200
// application/pdf, body is the file
```

### `GET /library`

```jsonc
// 200
{ "plans": [
  { "id": "5m_3bed_south", "plot": {...}, "summary": "3 bed, south facing, with sehan" },
  ...
] }
```

### Error shape (everywhere)

```jsonc
{ "error": { "code": "validation_error", "message": "...", "detail": [...] } }
```

## 4. LangGraph loop

### State

```python
# backend/app/loop/state.py
@dataclass
class LoopState:
    brief: Brief
    plot: Plot
    round: int = 0
    max_rounds: int = 10
    deadline_s: float = 120.0
    plan: Plan | None = None            # latest proposed
    best_plan: Plan | None = None       # lowest fail count seen
    report: CheckReport | None = None
    history: list[RoundRecord] = field(default_factory=list)
    repair_hints: list[str] = field(default_factory=list)
    llm_ok: bool = True
```

### Graph

```mermaid
stateDiagram-v2
    [*] --> parse_brief
    parse_brief --> draft : brief + plot ready
    draft --> validate_schema : LLM returned JSON
    validate_schema --> draft : invalid (repair_hints += error)
    validate_schema --> check : valid Plan

    check --> score : findings computed
    score --> finalize : no bylaw failures AND\n(advice failures == 0 OR round >= max/2)
    score --> revise   : failures remain AND round < max_rounds AND time_left > 15s
    score --> fallback_library : llm_ok == false OR time_left <= 15s

    revise --> validate_schema : LLM returned revised JSON

    fallback_library --> finalize
    finalize --> [*]
```

### Node sketch

- **`parse_brief`** — if `brief.raw_text` is set, LLM converts to structured `Brief` (schema-validated). Otherwise pass-through.
- **`draft`** — LLM produces a `Plan` matching the strict schema. Prompt includes: plot, brief, list of rules grouped by severity, 1–2 few-shot plans from `plan_library/`.
- **`validate_schema`** — Pydantic. On failure, append the error to `repair_hints` and route back to `draft` (same round number; counts against a per-round schema retry budget of 2).
- **`check`** — runs every rule applicable to this plot, returns a `CheckReport`.
- **`score`** — computes `(bylaw_fail, advice_fail)`. Updates `best_plan` if better. Decides the next edge.
- **`revise`** — LLM gets the plan, the report (with fix hints), and is asked for a minimal patch. Returns a full new plan (the LLM is not trusted to produce a correct JSON-patch).
- **`fallback_library`** — picks the nearest library plan by plot dimensions and brief vector, rewrites names to match the brief, re-checks, returns.
- **`finalize`** — saves `best_plan` + `report` + `history` to DB, emits SSE `done`.

### Termination

- Hard stop at `round == max_rounds` or `elapsed >= deadline_s`: emit the best plan with remaining issues listed.
- The loop never deletes failed attempts; `history` lets us debug and, later, learn what prompts help.
