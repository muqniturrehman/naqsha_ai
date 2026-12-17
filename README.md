# NaqshaAI

AI-assisted residential floor-plan designer for **5-marla plots in Lahore (LDA jurisdiction)**. The LLM proposes layouts; deterministic Python (Shapely) checks them against LDA bylaws and common Pakistani home conventions. One editor serves both homeowners (drag + drop) and architects (typed precision), no mode switch.

Final-year project, 4-person BS Data Science team, PUCIT · University of the Punjab, 2026.

> **Pre-design aid — not an approved drawing.** Every exported plan carries this stamp. We do not replace a licensed architect.

## Screenshots

| Landing (step 1: Brief) | AI is designing (step 2) | Editor + scorecard (step 3) |
| --- | --- | --- |
| ![Landing](docs/screenshots/landing.png) | ![Designing](docs/screenshots/designing.png) | ![Editor](docs/screenshots/editor-2d.png) |

| Finding → room highlight | 3D (cutaway, furniture, floor materials) | 3 variants side by side |
| --- | --- | --- |
| ![Compliance](docs/screenshots/compliance.png) | ![3D](docs/screenshots/view-3d.png) | ![Variants](docs/screenshots/variants.png) |

| Area schedule | PKR cost & materials | Read-only share link |
| --- | --- | --- |
| ![Areas](docs/screenshots/areas.png) | ![Cost](docs/screenshots/cost.png) | ![Share](docs/screenshots/share-readonly.png) |

Multi-page PDF (cover, plan, area schedule, cost, compliance):

![PDF](docs/screenshots/pdf.png)

## Demo in 60 seconds

```powershell
.\scripts\dev.ps1 -DemoMode      # no API key, no internet needed
```

Open <http://localhost:5173> and follow [`docs/demo_script.md`](docs/demo_script.md):
click a demo card → watch the design view → scorecard → click a finding →
Areas / Cost → Variants → 3D (Cutaway, Fly around) → Export PDF → Share.

--- | --- | --- | --- |
| `docs/screenshots/editor-2d.png` | `docs/screenshots/view-3d.png` | `docs/screenshots/compliance.png` | `docs/screenshots/pdf.png` |

---

## Quick start (Windows 11, PowerShell)

```powershell
# One-shot: creates venvs / installs deps as needed, then opens
# backend (uvicorn) and frontend (Vite) in two PowerShell windows.
.\scripts\dev.ps1                    # live LLM path (needs backend\.env)
.\scripts\dev.ps1 -DemoMode          # serve cached plans for the 5 demo briefs
```

Open <http://localhost:5173>.

### Manual

```powershell
# Backend
cd E:\naqsa-ai\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
uvicorn app.api.main:app --reload --port 8000

# In a second shell — frontend
cd E:\naqsa-ai\frontend
npm install
npm run dev
```

### Docker Compose (any OS)

```bash
docker compose up --build
# Then open http://localhost:8080
```

See [`docs/deployment.md`](docs/deployment.md) for Hugging Face Spaces and the full env-var list.

---

## Architecture

```
          ┌──────────────┐           ┌───────────────────┐
          │   Browser    │  SSE /    │  FastAPI backend  │
          │ Vite + React │  JSON/PDF │  (uvicorn)        │
          │ three.js 3D  │ <───────> │                   │
          └──────────────┘           │  ┌─────────────┐  │
                                     │  │ AI loop     │──┼─► OpenAI-
                                     │  │ (designer + │  │   compatible
                                     │  │  evaluator) │  │   LLM
                                     │  └─────────────┘  │  (Groq default)
                                     │  ┌─────────────┐  │
                                     │  │ Rule engine │  │
                                     │  │  (Shapely)  │  │
                                     │  └─────────────┘  │
                                     │  ┌─────────────┐  │
                                     │  │  SQLite /   │  │
                                     │  │  Postgres   │  │
                                     │  └─────────────┘  │
                                     └───────────────────┘
```

| Layer | Stack | Purpose |
| --- | --- | --- |
| Frontend | Vite · React 18 · TypeScript · Tailwind · Zustand · react-konva · react-three-fiber | SPA editor, 2D canvas, 3D view |
| Backend | FastAPI · Pydantic v2 · Shapely 2 · SQLAlchemy 2 | API, geometry, rule engine, PDF export |
| AI | Custom loop + MockLLM / OpenAI-compatible client (default **Groq llama-3.3-70b-versatile**) | Brief parsing, plan design, NL edits, explain, suggest-fixes |
| Data | YAML rules in `/rules`, team-drawn JSON plans in `/plan_library` | Deterministic check inputs |

### Monorepo layout

```
naqsa-ai/
├── backend/            FastAPI + rule engine + AI loop + PDF export
│   ├── app/            Python package — see api/, ai/, checks/, geometry/, library/, export/
│   ├── tests/          pytest
│   ├── demo_cache/     Pre-rendered plans for the 5 demo briefs (Phase 10)
│   └── Dockerfile
├── frontend/           Vite + React + TS
│   ├── src/
│   │   ├── components/ UI, canvas, 3D scene, inspector, chat box
│   │   ├── lib/        pure helpers (geometry, scene3d, ftin, edit, snap)
│   │   ├── state/      Zustand store
│   │   └── api/        typed fetch client + SSE
│   └── Dockerfile
├── rules/              LDA bylaw + advice rules as YAML
├── plan_library/       15 hand-drawn reference plans as JSON
├── tests/briefs/       30 sample briefs for the eval harness
├── docs/               design notes + reports (see table below)
├── scripts/dev.ps1     one-command Windows launcher
└── docker-compose.yml
```

### Important docs

| File | Topic |
| --- | --- |
| [`CLAUDE.md`](CLAUDE.md) | Product vision + non-negotiable rules |
| [`docs/decisions.md`](docs/decisions.md) | Phase-by-phase design decisions |
| [`docs/eval_results.md`](docs/eval_results.md) | 30-brief eval harness output |
| [`docs/nl_edit_examples.md`](docs/nl_edit_examples.md) | 10 natural-language edit demos |
| [`docs/editor_test_checklist.md`](docs/editor_test_checklist.md) | Manual test flow for the editor |
| [`docs/deployment.md`](docs/deployment.md) | Docker + HF Spaces |
| [`docs/fyp_report_notes.md`](docs/fyp_report_notes.md) | FYP report crib notes |

---

## How to add a new rule (YAML only)

Rules are **data, never hard-coded**. Each rule is one entry in a YAML file under `/rules/`.

```yaml
# rules/lda_setbacks.yaml
- id: lda_min_front_setback_5marla
  title: Minimum front setback (5 marla)
  kind: bylaw                  # "bylaw" = legally enforceable, "advice" = best practice
  applies_to:
    authority: LDA
    plot_size_marla: {min: 4.5, max: 5.5}
  check_type: min_front_setback
  params:
    min_ft: 5
  unit: ft
  severity: error              # "error" | "warning" | "info"
  source_document: LDA BZR 2019 (amended 2020)
  clause: §4.3.1               # if the clause is not verified, set verified: false
  verified: true
  fix_hint: Move the forward-most room back from the road.
  interpretation_note: |
    LDA treats the carpeted road edge as y=0 for front-setback purposes.
```

Steps:

1. Pick a `check_type` that already exists in `backend/app/checks/checks.py` (or add a new one if you really need new geometry logic — rare).
2. Fill in the fields. If you don't have the real clause in front of you, set `verified: false` and add a `# TODO: confirm from LDA BZR 2019 clause ...` comment. The UI shows unverified findings as "Provisional".
3. Reload the backend. The YAML result is cached but busts on process restart.
4. Add one test under `backend/tests/test_checks_unit.py` asserting pass / fail on a tiny plan.

**Never invent bylaw numbers** — CLAUDE.md non-negotiable.

## How to add a library plan

A library plan is a complete `Plan` JSON matching `docs/plan.schema.json`. The AI loop uses them as retrieval examples.

```powershell
# 1. Draft the plan JSON by hand (or copy an existing one under plan_library/).
# 2. Validate + import.
cd E:\naqsa-ai\backend; .\.venv\Scripts\Activate.ps1
python -m app.scripts.validate_library ..\plan_library\my_new_plan.json
python -m app.scripts.import_plan ..\plan_library\my_new_plan.json
# 3. (Optional) Render a PNG for the report.
python -m app.scripts.render_plan ..\plan_library\my_new_plan.json
```

The loader picks up anything in `/plan_library` on startup.

## How to switch LLM provider

The backend speaks **any OpenAI-compatible API**. In `backend/.env`:

```dotenv
# Groq free tier (default)
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_API_KEY=gsk_xxx
OPENAI_MODEL=llama-3.3-70b-versatile

# OpenAI
# OPENAI_BASE_URL=https://api.openai.com/v1
# OPENAI_API_KEY=sk-xxx
# OPENAI_MODEL=gpt-4o-mini

# Together.ai
# OPENAI_BASE_URL=https://api.together.xyz/v1
# OPENAI_API_KEY=...
# OPENAI_MODEL=meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo
```

If the key is empty or literally `changeme`, the backend falls back to a
`MockLLM` wired to the library responder — the app still works for demos.

## Testing

```powershell
# Backend (262 tests)
cd E:\naqsa-ai\backend; .\.venv\Scripts\Activate.ps1
pytest

# Frontend (42 tests)
cd E:\naqsa-ai\frontend
npm run lint
npm run test
npm run build
```

## Known limitations

- **5 marla / LDA only.** The data model supports more, but rules and library plans don't yet cover 7/10 marla, 1 kanal, DHA/CDA/KDA.
- **Ground floor only.** The data model supports multi-floor; the AI loop and editor don't exercise it yet.
- **Furniture is approximate**; axis-aligned blocks placed by simple anchor rules. Visual aid, not an interior design.
- **Cost estimate is indicative.** Rates in `backend/app/estimate/rates_lahore.yaml` (sources listed there); not a BOQ.
- **Variants** come from the 15-plan library (five distinct layouts) plus the design-loop plan.
- **Share links** are read-only snapshots of one saved version; reachable wherever the server is.
- **DXF export is a stub.** PDF export works end-to-end.
- **Mobile browsers:** desktop-first UI; the editor is usable on tablets but not optimised for phones.
- **No account / auth layer.** SQLite projects are per-server; mount a volume if you need persistence across container restarts.
- **Groq free tier rate-limits aggressively.** Use `NAQSHA_DEMO_MODE=1` for demos.
- **Not a licensed drawing.** Everything the app produces is marked "Pre-design aid — not an approved drawing."

## Contributing (internal)

See [`CLAUDE.md`](CLAUDE.md) for the product rules and [`docs/decisions.md`](docs/decisions.md) for rationale behind each phase. Keep changes small and runnable. End-of-phase reports append to `docs/decisions.md`.

## License

Not yet set. Intended for FYP demo and academic review; contact the authors before redistribution.
