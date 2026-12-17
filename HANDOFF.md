# NaqshaAI — Knowledge transfer (17 Dec 2026, night before investor demo)

Read this together with `CLAUDE.md` (project rules — still binding) and the
"Pre-demo upgrade" section at the end of `docs/decisions.md`.

## 0. Update (17 Dec, late): branch `demo-overhaul`

Realistic layouts, architectural 2D plan, editable furniture (2D + 3D),
shared-wall resizing, room swap, and a **Present** screen. See the
"Demo overhaul" section at the end of `docs/decisions.md` and the new
`docs/demo_script.md`. Landing cards are now 2-bed ground floors.

## 1. Current state

- **Investor demo is 18 Dec 2026.** Priority now is a stable demo, not new features.
- PR #1 (`predemo-upgrade`) is **merged into `main`**: circulation bug fix + 8 upgrades.
- PR #2 (`fix-devps1`) **may not be merged yet**: fixes `scripts/dev.ps1` line 44,
  where PowerShell parsed `(Join-Path $repo "backend")[dev]` as an array index
  (`MissingArrayIndexExpression`). PowerShell parses the whole script first, so
  this line breaks `dev.ps1` even when that branch never runs.
  Fix: `& $venvPy -m pip install -e "$(Join-Path $repo 'backend')[dev]"`.
- Developer machine: Windows 11, PowerShell, repo at `E:\naqsa-ai`.
- **Venv gotcha:** the user had a `.venv` active at the **repo root**, but
  `dev.ps1` expects `backend\.venv`. Use `backend\.venv` for everything.
- Tests at hand-off: backend 262 pass + `ruff check .` clean; frontend 42 pass,
  `npm run lint`, typecheck and `npm run build` clean.

## 2. Run it (PowerShell)

```powershell
cd E:\naqsa-ai
git checkout main; git pull origin main
git pull origin fix-devps1                      # only if PR #2 isn't merged yet
cd backend
python -m venv .venv                            # only if backend\.venv is missing
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
cd ..\frontend; npm install; cd ..
.\scripts\dev.ps1 -DemoMode                     # http://localhost:5173
```

Manual fallback (two windows):

```powershell
cd E:\naqsa-ai\backend; .\.venv\Scripts\Activate.ps1; $env:NAQSHA_DEMO_MODE="1"; uvicorn app.api.main:app --reload --port 8000
cd E:\naqsa-ai\frontend; npm run dev
```

Tests:

```powershell
cd E:\naqsa-ai\backend; .\.venv\Scripts\Activate.ps1; pytest; ruff check .
cd E:\naqsa-ai\frontend; npm run lint; npm run test; npm run build
```

Do **not** run `npm audit fix --force` (6 audit warnings are routine; forcing can break the build).

## 3. What was built (map of the code)

| # | Feature | Backend | Frontend |
|---|---|---|---|
| 1 | Circulation fix (30/30 → 0/30 eval failures) | `app/geometry/openings.py` (hub doors, attached-bath doors, `_repair_connectivity`), `app/scripts/generate_library.py` (LAYOUT_C kitchen moved) | — |
| 2 | Guided flow: landing → "AI is designing" → workspace | — | `Landing.tsx`, `DesigningView.tsx`, `TopBar.tsx` (stepper), `WorkspaceLeft.tsx` (icon rail, collapsible), `hooks/useGenerate.ts`, `App.tsx` |
| 3 | Compliance scorecard + click-to-highlight | `/plans/check` now also returns `score` | `Scorecard.tsx`, `ComplianceList.tsx` (`grade()`, `Row`), highlight in `PlanCanvas.tsx` + `Scene3D.tsx` |
| 4 | PKR cost + area schedule | `app/estimate/` (`cost.py`, `schedule.py`, `rates_lahore.yaml`), `POST /plans/estimate` | `CostPanel.tsx`, `AreaPanel.tsx`, `hooks/useEstimate.ts` |
| 5 | 3 variants | `app/ai/variants.py`, `POST /plans/variants` | `VariantsModal.tsx`, `state/variants.ts` |
| 6 | 3D: furniture, floor materials, fly-around | — | `lib/scene3d.ts` (FURNITURE table), `lib/floorTextures.ts`, `editor/Scene3D.tsx` |
| 7 | Multi-page PDF | `app/export/pdf.py` (cover, plan, schedule, cost, compliance, 3D snapshot) | `TopBar.tsx` sends `cost_tier`, `rate_per_sqft` |
| 8 | Read-only share links | `app/api/routers/share.py`, `ShareLink` table in `app/api/db.py` | `ShareDialog.tsx`, `/?share=TOKEN` loader in `App.tsx`, `ui.readOnly` in store |

Store additions: `useStore().ui` (`screen`, `leftTab`, `leftCollapsed`, `readOnly`,
`costTier`, `customRate`, `liveScore`, `variantsOpen`).

## 4. Demo mode — how it works

- `NAQSHA_DEMO_MODE=1` → `/plans/generate` serves `backend/demo_cache/*.json` matched on
  brief text (`app/api/demo_cache.py`). No API key or internet needed.
- The 3 landing cards (`frontend/src/lib/demoBriefs.ts`) have their own cache files
  `card_family.json`, `card_sehan.json`, `card_compact.json`, keyed on the **full card text**.
  **Keep the card text identical** to `LANDING_CARDS` in `app/scripts/build_demo_cache.py`.
  Rebuild: `python -m app.scripts.build_demo_cache` (from `backend`).
- The three cards give three different layouts (scores ~97 / 94 / 95).
- Only "Explain" / "Suggest fixes" / AI edit need a real key in `backend\.env`.
- Click path for the demo: `docs/demo_script.md`.

## 5. Bugs fixed during this pass (pre-existing)

- Frontend never sent `brief.raw_text` → demo cache matched on facing only. Fixed in `useGenerate.ts`.
- PDF export returned 500 for non-Latin project names (em dash, Urdu) → RFC 5987 `filename*` header.
- `useLiveCheck` looped every 400 ms (derived wall write-back re-triggered the check) → guarded by `lastDerived`.
- drei `<Environment preset>` fetched an HDR from a CDN → removed (offline demo).
- Google Fonts → self-hosted `@fontsource/inter` + `noto-nastaliq-urdu`.
- Save used blocking `window.prompt` → uses top-bar project name.

## 6. Known limitations (say these honestly if asked)

- All LDA numeric limits (setbacks, coverage, FAR, height) are **Provisional** (`verified: false`).
  Every library plan fails the provisional front/rear setback → shows as 2 legal warnings.
- In layout B (sehan) Bedroom 2 is reached through Bedroom 1 (check allows it).
- Cost rates/quantities are indicative thumb rules (sources listed in `rates_lahore.yaml`).
  Two area bases on purpose: **covered** (rule basis, excludes car porch) vs **built-up** (cost basis, includes porch).
- Variants B/C come from a 15-plan library with only 5 distinct layouts.
- PDF font has no Urdu glyphs (Urdu names show as boxes inside the PDF).
- Share links only work where the server is reachable (same laptop/LAN in a local demo).
- Frontend bundle > 500 kB warning (three.js chunk is lazy-loaded; harmless).

## 7. Rules to keep (from CLAUDE.md)

- LLM never decides compliance; checks are deterministic Python; rules live in YAML.
- Never invent bylaw numbers; unverified → `verified: false` + TODO, shown as "Provisional".
- One interface, no modes (the left rail is panels, not a mode switch).
- Every export says "Pre-design aid — not an approved drawing".
- Give the developer PowerShell commands; append decisions to `docs/decisions.md`.

## 8. Suggested next steps (after the demo)

1. Merge PR #2 if still open.
2. Confirm LDA clause values with the compliance lead and flip rules to `verified: true`.
3. Add a rear passage / redesign template B so bedrooms aren't reached through bedrooms; add more distinct library layouts (better variants).
4. Register an Urdu-capable font for the PDF.
5. Optionally make `dev.ps1` detect a root `.venv` and warn.
