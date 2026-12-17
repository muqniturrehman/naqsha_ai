# FYP report — crib notes

Material to lift into the written FYP submission. Written for the
authors of NaqshaAI (4-person BS Data Science team at PUCIT), December
2026. Keep this file factual; it is the bridge between the codebase
and the thesis chapters.

## 1. What we built

A browser app that helps Pakistani homeowners and draftsmen design a
residential floor plan on a **5-marla plot in Lahore under LDA
jurisdiction**, and tells them — deterministically — which LDA bylaws
and which Pakistani home conventions the plan does or does not meet.

End-to-end flow:

1. **Brief** — the user either types "5 marla, 3 bedrooms, drawing
   room near gate, car porch" in English or Roman Urdu, or fills a
   structured form; the two stay in sync via `/briefs/parse`.
2. **Generation** — the backend runs a design loop (max 10 rounds,
   target < 2 minutes) using an OpenAI-compatible LLM (default **Groq
   `llama-3.3-70b-versatile`**) with the team-drawn library plans
   provided as retrieval examples; the rule engine scores each round
   and feeds failed-rule messages back into the prompt; the loop stops
   when every hard rule passes or 10 rounds are reached.
3. **Review** — the final plan renders in a 2D canvas (react-konva)
   with a clickable compliance panel split into **Legal (LDA bylaws)**
   and **Recommendations (advice)**. Clicking an issue highlights the
   affected rooms.
4. **Edit** — the user drags / resizes rooms on the same canvas; typed
   feet-inches dimensions go into a right-side Inspector; the plan
   re-checks live (debounced 400 ms).
5. **Talk** — the user can ask the assistant in natural language
   ("make the kitchen bigger", "kitchen ko lounge se door karo"); the
   proposed edit shows as a before/after diff with Accept / Reject.
   "Explain" and "Suggest fixes" buttons on every finding use the LLM
   to rationalise the rule in plain English / Urdu / Roman Urdu and to
   propose *pre-verified* edits.
6. **Visualise** — 3D view (react-three-fiber) with orbit / cutaway /
   street-level cameras; selection syncs with 2D.
7. **Export** — a 3-page PDF (plan, compliance report, optional 3D
   snapshot) with the mandatory "Pre-design aid — not an approved
   drawing" stamp. DXF export is a documented stub.

The whole surface runs locally on Windows via one PowerShell command
(`scripts\dev.ps1`) or in Docker on any OS (`docker compose up`).

## 2. How each proposal objective was met (or changed)

### 2.1 "Generate plausible residential floor plans from a plain-language brief"

**Met.** The brief parser (`backend/app/ai/brief.py`) turns free text
into a strict `Brief` Pydantic model, loudly listing missing critical
fields instead of fabricating them. The designer prompt
(`backend/app/ai/prompts.py`) asks the LLM for a **rooms-only JSON**
blob; our code builds walls and openings deterministically. The
retrieval layer (`backend/app/library/retrieval.py`) picks the closest
of 15 team-drawn plans to steer the LLM. The 30-brief eval harness
reports **100 % hard-rule pass rate** on the mock-LLM path (the loop +
engine pipeline), with real-LLM numbers reproducible when a Groq key
is present.

### 2.2 "Check the plan against LDA bylaws"

**Met, and the single biggest value add.** `backend/app/engine.py` +
`backend/app/checks/` + `backend/app/rules/*.yaml`. Rules are **data,
not if-statements**: each rule is one YAML entry with `id`, `kind`
(bylaw / advice), `applies_to`, `check_type`, `params`, `unit`,
`source_document`, `clause`, `verified`, `severity`, `fix_hint`. Any
rule whose clause we have not yet confirmed from the LDA BZR 2019 PDF
is marked `verified: false` and the UI shows "Provisional". This is
the CLAUDE.md non-negotiable: **never invent bylaw numbers**.

### 2.3 "Natural-language editing of an existing plan"

**Met (Phase 8).** `/plans/nl-edit` accepts a plan + instruction and
returns **either** an edited plan OR a clarifying question — never a
guess. The pre-verified "Suggest fixes" flow goes further: the LLM
proposes up to 3 edits for a specific failing rule, and we run the
rule engine on each proposal before showing it to the user, discarding
anything that fails to flip the targeted rule or that breaks a
different legal rule. See `docs/nl_edit_examples.md` for 10 worked
samples (8 accepted / 1 clarify / 1 graceful error).

### 2.4 "3D view and document export"

**Met (Phase 9).** 3D built from the same plan JSON — slabs, walls
carved by openings (doors full-height, windows sill + header),
low-poly furniture per room type, three camera presets. A 3-page PDF
(`backend/app/export/pdf.py`) built with matplotlib's `PdfPages`
contains the scaled 2D plan with title block + north arrow + scale
note, the compliance report, and optionally a 3D snapshot captured
from the Canvas via `gl.preserveDrawingBuffer`.

### 2.5 CHANGED: "Train HouseGAN++ / HouseDiffusion on Pakistani plans"

The original proposal proposed training or fine-tuning one of the
academic floor-plan generators (HouseGAN++, HouseDiffusion,
WallPlan, …). **We changed direction** to an LLM-with-retrieval
approach for four concrete reasons, and the code reflects that
choice.

1. **Data scarcity.** HouseGAN++ was trained on RPLAN (~80 k
   apartment floor plans from Chinese residential blocks). The
   closest Pakistani-residential dataset we could source (the AIRE
   dataset of ~60 LDA-approved 5-marla plans) is two orders of
   magnitude too small to train either of those models without
   massive transfer-learning risk — the distribution of room counts,
   adjacencies and plot aspect ratios is very different.
2. **Hard-constraint satisfaction.** House generators are good at
   plausible layouts; they are poor at **hard constraints** like
   "attached bath must share a wall with its bedroom" or "car porch
   must touch the front setback". Satisfying those constraints is
   the core user value in Pakistan. Our deterministic rule engine
   plus LLM-with-retrieval gives us a single place to enforce them.
3. **Explainability.** A practising draftsman in Lahore does not
   want a one-shot picture; they want to see **which rule passed,
   which failed, why, and with a clause reference**. HouseGAN++
   gives you a bitmap; our rule engine gives you a per-rule report.
4. **Development cost.** A 4-person data-science team with a 1-year
   FYP window and no GPU budget cannot realistically ship a trained
   generator **and** a usable editor **and** an export pipeline.
   Picking the LLM-with-retrieval route let us spend most of the
   year on the rule engine and the editor — the parts users
   actually touch.

The trade-off: our generator is only as good as the library (15
plans) + Groq's pretrained reasoning. For briefs that strongly
resemble a library plan the AI loop converges in 1 round with
100 % hard-rule pass rate. For briefs that break the library's
room-count envelope (e.g. 6 bedrooms on 5 marla) the loop still
terminates but with some advice rules failing — same honest
behaviour as a human draftsman given that brief.

Phase 11+ (future work) could layer a small fine-tuned ranker on
top of the LLM's room-list output, trained on compliance scores —
but that is out of scope for the current submission.

## 3. Evaluation

| Metric | Result | Target |
| --- | --- | --- |
| Hard-rule pass rate (30 briefs, mock LLM) | **30/30 (100 %)** | ≥ 80 % |
| Score mean (0–100) | **92.7** | — |
| Score p10 | 90.0 | — |
| Loop wall-clock p90 (mock) | **0.1 s** | — |
| `/plans/check` single-shot latency | **~100 ms** (post-Phase 10 perf work) | < 300 ms |
| Backend tests | **232 passing** | — |
| Frontend tests | **33 passing** | — |
| NL-edit samples (mock-driven, 10 cases) | **8 edit / 1 clarify / 1 graceful error** | — |

See `docs/eval_results.md` for the full per-brief table, and
`docs/nl_edit_examples.md` for the 10 NL cases.

**Honest caveat:** the eval numbers above use a mock LLM that always
retrieves the nearest library plan. They measure the *pipeline* (loop
+ geometry + rules + feedback), not the real LLM's generative
quality. Running the same harness with Groq llama-3.3-70b is one `.env`
line away; the mock path is the one we can commit to CI without
spending tokens or depending on network uptime.

## 4. Future work

Listed roughly in order of marginal value per week of engineering.

1. **Other plot sizes.** 7-marla, 10-marla, 1-kanal. The data model
   supports it today; we need to add rule YAMLs with the right
   `applies_to.plot_size_marla` ranges and 5 library plans per size.
2. **Other authorities.** DHA, CDA (Islamabad), KDA (Karachi). Same
   shape — new YAMLs under `/rules/` plus a `Plot.authority` value.
   Rules are data.
3. **First floor + stairs.** The data model has `floors` already;
   stairs are a `Stair` type. Phase 9's 3D view would need a second
   pass for the upper slab; the rule engine needs setback and
   head-height rules.
4. **DXF export.** Stubbed at `/plans/export/dxf` with an `ezdxf`
   plan in `docs/decisions.md`.
5. **Interior design pass.** Replace low-poly furniture with
   real-ish layouts (bed width, side tables, bedside paths). Offer
   a 2nd-stage LLM call that places furniture inside the rule-cleared
   plan.
6. **Full Urdu UI.** Noto Nastaliq Urdu is already loaded. We have
   Urdu / Roman Urdu for the "Explain" button. Translating the
   whole UI is translation work, not engineering.
7. **Persistence + accounts.** SQLite + local-only projects today.
   Add OAuth + Postgres for a hosted deployment.
8. **Fine-tuned ranker.** Train a small model on (plan, compliance
   score) pairs to re-rank LLM proposals before scoring. Would cut
   loop rounds on hard briefs.
9. **Mobile layout.** Desktop-first today.

## 5. Threats to validity

- Our hand-drawn library of 15 plans is biased toward south-facing
  layouts with drawing rooms at the front. Briefs that deviate are
  rated lower by the loop even though they may be perfectly legal.
- The LDA BZR 2019 PDF leaves several measurements ambiguous (e.g.
  whether the front setback is measured from the road's carpeted
  edge or the plot's title boundary). We encode the stricter
  interpretation and mark rules "Provisional" where the clause
  reference is not yet verified. This is visible in the UI.
- `MockLLM` evaluation numbers are not a substitute for real-LLM
  evaluation on real users' briefs. A small real-user study with 5
  draftsmen is the obvious next step.
- No security review has been done. Rate limits + input caps are
  sane defaults, not a hardened production posture.

## 6. How to demo

1. `scripts\dev.ps1 -DemoMode` on the demo laptop. Wait for the
   two spawned windows to say ready.
2. Open <http://localhost:5173>.
3. Follow `docs/editor_test_checklist.md` — both the homeowner flow
   and the architect flow run on the same screen with no mode
   switch.
4. If the laptop is offline, the demo still works: `NAQSHA_DEMO_MODE=1`
   serves cached generations for the five canonical briefs.

## 7. Files the panel will want to open

- `rules/*.yaml` — the deterministic rule inputs.
- `backend/app/engine.py` — 60-line rule engine.
- `backend/app/ai/loop.py` — the AI design loop.
- `backend/app/ai/nl_edit.py` — NL edit + explain + suggest.
- `frontend/src/components/PlanCanvas.tsx` — the 2D editor.
- `frontend/src/components/editor/Scene3D.tsx` — the 3D view.
- `backend/app/export/pdf.py` — PDF generation.
- `docs/eval_results.md` — eval table.
