# Decisions Log

Append-only.  Every non-obvious engineering choice goes here, with the
reasoning, so that future decisions have context and old ones can be
revisited intentionally.

## Phase 0 — Design

- **SSE over polling** for job progress (`GET /jobs/{id}/stream`).
  The AI loop emits 10–30 events over ~90 s and is server-driven; SSE is
  one open connection and reads cleanly with the browser's native
  `EventSource`.  Polling would either lag or hammer; WebSockets are
  overkill because the client never pushes.

- **Front-left origin, +y into the plot**.  Keeps the road at `y = 0`,
  which makes front setback `= min(room.y)` — the most common check.
  `plot.facing` is kept for sun orientation only.

- **Rooms are the source of truth; walls regenerate.**  Openings carry
  a logical key (sorted room-id pair + canonical segment) in addition to
  their cached `wall_id`, so they survive wall rebuilds and get flagged
  as "orphaned" when they cannot be re-attached.  The LLM is never
  allowed to silently resolve orphans.

- **Wall thickness lives on the wall, not the room.**  Defaults: 0.75 ft
  (9 in) exterior, 0.375 ft (4.5 in) interior non-bearing.  Both are
  overridable per wall in the inspector.

- **Schema retries don't advance the round counter.**  The loop has a
  per-round budget of 2 schema-repair retries; only genuine
  check-failure revisions use up one of the 10 rounds.

## Phase 1 — Project skeleton and geometry core

- **Marla size is configurable, default 225 sq ft.**  Lahore conventionally
  uses 225 sq ft per marla; some private societies (parts of DHA / Bahria)
  use 272.25 sq ft.  The value lives in `app.config.Settings` and can be
  overridden by `NAQSHA_MARLA_SQ_FT`; every conversion goes through
  `app.geometry.units`, so there is exactly one place to change.

- **One units module per language.**  `backend/app/geometry/units.py` is
  authoritative for the backend; the frontend will mirror it in
  `src/units.ts` and a test will compare both against a shared JSON
  fixture.  Nothing else is allowed to convert ft ↔ ft-in ↔ marla.

- **Default wall thicknesses are assumptions, not bylaws.**  9 in exterior
  and 4.5 in interior (non-bearing) are common for 5-marla residential
  construction in Lahore.  They live in `Settings` and are flagged in
  `/plan_library/README.md` and `/docs/04_risks_and_questions.md` as
  assumptions to confirm with the compliance lead.

- **Snap tolerance = 0.5 in (0.0417 ft).**  Anything closer than that is
  treated as the same point when regenerating walls and computing shared
  edges, so a user nudging a room by a sub-inch amount does not create
  phantom slots.  The overlap/outside-plot threshold is tighter
  (0.01 ft ≈ 0.12 in) because an overlap larger than that is a real
  modelling error.

- **Wall UUIDs are UUIDv5, deterministic.**  Namespace `NAMESPACE_URL`,
  seed is `wall|<sorted room ids>|<canonical segment>`.  Regenerating the
  walls of an unchanged plan produces the same UUIDs, so undo / redo and
  stable opening references work.

- **Room "width" is the shortest side of the minimum rotated
  bounding rectangle.**  For rectangular rooms this is the obvious clear
  width; for L-shapes it is the width of the thickest leg, which is a
  reasonable proxy for bylaw "minimum clear width" rules.  We will revisit
  if a specific check requires the inscribed rectangle instead.

- **`covered_area` excludes `lawn`, `open_courtyard`, and `car_porch`
  by default.**  The actual LDA treatment of an open car porch is still
  TBD (see `docs/04_risks_and_questions.md`, Q4); the exclusion is a
  parameter, not a hard-coded rule, so flipping it later is a one-liner.

- **Front-left origin: implementation note.**  `plot_polygon` is
  `box(0, 0, width_ft, depth_ft)`.  Front setback measures from `y = 0`.
  Sample plans place their car porches / drawing rooms in the `y < 15`
  band so the convention is visible.

- **Shapely 2 on Windows: no system GEOS build needed.**  The
  pre-built wheel on PyPI works on Python 3.11 and 3.12 straight out of
  `pip install`.

## Phase 2 — Deterministic rule engine

- **Rules are a YAML list, one check per entry; schema is `extra="forbid"`
  on the Rule Pydantic model.**  Unknown fields fail loudly at startup
  rather than being silently ignored — important because the LLM will
  eventually emit rule-like structures and we don't want it inventing fields.

- **Only two bylaw rules are `verified: true`**: `lda.rooms_inside_plot_5marla`
  and `lda.rooms_do_not_overlap`.  Both are pure geometry, independent of
  any LDA citation.  Every other bylaw rule ships `verified: false` with a
  "TBD" clause and the UI tag "Provisional".  The compliance report has two
  bools (`is_legally_compliant` ignoring provisional, and
  `is_legally_compliant_including_provisional` counting them) so the team
  can see the real-world status either way without changing the data.

- **A single `Finding` per rule run, aggregating per-room details inside
  `affected`.**  Rejected an earlier design that emitted one Finding per
  room: it made the report noisy and made "did rule X pass?" require a
  reduction.  The aggregate form keeps the report scannable and the
  `affected` map lets the UI still highlight specific rooms.

- **Check functions dispatch via `app.checks.registry.REGISTRY`.**  Adding
  a rule of an existing `check_type` requires only a YAML entry.  Adding a
  new `check_type` requires one function and one line in the registry; the
  loader test asserts every rule's `check_type` is registered.

- **"Effectively exterior wall" for light/ventilation** = exterior wall OR
  a wall shared with a room of type `open_courtyard` / `lawn`.  This makes
  a sehan-facing kitchen pass `room_ventilator_or_window` without needing
  a separate rule for internal courtyards.

- **Entrance detection is a convention, not a flag.**  The entrance room
  is the one containing a `door` opening on an exterior wall closest to
  the road (lowest `y`).  No explicit `is_entrance` field on the model —
  we tried that in draft and it was redundant.

- **`add_standard_openings_sample_01` / `_sample_02` test fixtures** —
  sample JSON files stay pure geometry (no openings); the fixtures bolt on
  realistic doors and windows at test time.  This keeps the samples
  readable and lets a fresh reader see "just rooms" first.  Doors and
  windows are added via `_openings_helper.py` which uses the existing
  wall regenerator — it never invents wall UUIDs, so it can't drift.

- **Threshold tuning for 5-marla reality**: `min_bedroom_area` at 80 sq ft
  and `min_bedroom_width` at 8 ft are the rule-of-thumb minimums we picked
  after measuring real 5-marla plans; the previous 100 sq ft / 9 ft fail
  almost every realistic layout.  Both rules are provisional and marked
  "confirm with team" in the YAML.

- **`parking_present` default size: 8 × 12 ft.**  A full car parking space
  is 8 × 15, but a *car porch* in LDA residential practice is commonly
  10–12 ft deep because the car can partially project under the awning or
  beyond the plot line.  Confirming with the compliance lead.

- **Unicode in text output**: the CLI's text summary uses ASCII (`<-> >= <= x`)
  so it prints under Windows `cp1252` without a `PYTHONIOENCODING` override.
  Unicode arrows looked nicer but broke `print()` on default consoles.

## Phase 3 — Plan library and similarity search

- **Library is generated, not hand-written per file.**  The 15 library
  plans in `plan_library/lib_*.json` are emitted by
  `app.scripts.generate_library` from three base layouts (A: east-kitchen,
  B: sehan, C: 2-bed compact) plus two feature variants (servant quarter,
  prayer room) × four facings.  Rationale: 15 near-identical JSON files
  are a maintenance trap; a generator keeps the layouts terse and lets us
  re-stamp deterministic UUIDs with one command.  If a designer wants a
  one-off layout, they add it to `LAYOUT_*` or import a hand-drawn file
  via `app.scripts.import_plan`.

- **No FAISS.**  With ~20 library plans and ten-ish features per plan,
  a linear scan runs in microseconds and the distance function is fully
  legible: see `app.library.features.distance`.  Revisit FAISS only if the
  library passes a few hundred plans AND we move to learned embeddings.

- **Feature weights hand-picked.**  Bedroom count dominates (weight 4),
  then plot area (5 per 100%-of-plot diff) and car-porch presence (2).
  Facing mismatch is weight 2, so a wrong-facing plan loses to a
  right-facing one even when one amenity is missing — matches the
  intuition that facing is harder to change than, say, swapping a store
  for a prayer room.  A regression test (`test_bedroom_mismatch_dominates`)
  pins this.

- **Brief features vs plan features share one dataclass.**  Fields the
  brief cannot supply (sehan presence, kitchen position, covered ratio)
  are `None`; the distance function treats `None` on either side as
  "don't care".  This is simpler than two dataclasses + a mapping.

- **Kitchen position is three buckets, not a continuous number.**  front
  (y centroid < 1/3 of depth), middle (between), rear (> 2/3).  Users
  think in buckets ("kitchen at the back"), and a weighted distance on
  three buckets is well-defined; a continuous number would make both the
  weight and the brief-side input awkward.

- **Adaptation is axis-aligned scaling with a ±15% guard-rail.**  The
  LLM-fallback path is "find the most similar library plan, scale it onto
  the user's plot".  ±15% is generous enough to cover the three main
  marla sizes' width/depth variation but tight enough that proportions
  stay sensible; outside that we refuse rather than return a freakish
  layout.  Walls and openings are dropped on adaptation — the caller
  regenerates walls and re-attaches openings by logical key (Phase 2's
  rule).  This keeps the adapt function pure and side-effect free.

- **Hard-rule subset for library acceptance.**  `validate_library` and
  `import_plan` enforce `lda.rooms_do_not_overlap` and
  `lda.rooms_inside_plot_5marla` as acceptance gates.  Provisional
  bylaw failures (setbacks) are informational — library plans fill the
  plot deliberately, so flunking those every time would be noise.

- **Imported plans get fresh UUIDs.**  `import_plan` reassigns the
  `plan_id` and every room id deterministically from the target filename
  so two independent imports of the same file collide predictably rather
  than silently clashing with ids already in the library.  `attached_to`
  references are rewritten in a second pass.

## Phase 4 — AI generation loop

- **LLM returns rooms only; our code generates walls and openings.**
  The designer prompt asks for a list of axis-aligned rectangles with
  type + name, nothing else. Wall regeneration and opening placement
  are done deterministically in Python. This is the single biggest
  lever for keeping LLM output valid: the model cannot produce
  contradictory walls, orphaned doors or windows on non-existent
  surfaces, because it never emits them.

- **Hand-rolled state machine over LangGraph.** The loop is: draft →
  check → score → (continue with fix hints | stop | fallback). A linear
  chain with one retry branch does not need a graph engine. Adding
  `langgraph` would pull in `langchain-core`, grow the install and
  obscure 60 lines of straight-line Python. We will revisit if we add
  parallel branches (e.g. two designer variants competing) or human-
  in-the-loop pauses, where LangGraph's checkpointing starts to matter.

- **Zero HTTP dependency: stdlib `urllib`.** The LLM client is OpenAI-
  compatible and provider-agnostic (base URL / model / key from env,
  defaults to Groq `llama-3.3-70b-versatile`). Avoiding `requests` /
  `httpx` keeps the wheel-less install story simple on Windows and
  removes a security-review surface. Retries (3×, exponential) handle
  the usual 429/5xx/connect-reset.

- **MockLLM is a first-class citizen.** The real client and the mock
  implement the same `LLM` protocol, so every test and the eval
  harness can run offline. `library_responder()` makes the mock behave
  like an ideal LLM: it returns the retrieval top-1 library plan for
  the designer prompt and a regex-parsed brief for the brief prompt.
  Numbers from the mock describe the loop + geometry + rule-engine
  pipeline, **not real model quality** — the eval report says so
  explicitly whenever the mock is used.

- **Score = weighted sum of 5 deterministic components.** hard-rules
  (40), advice (20), space efficiency (10), brief satisfaction (20),
  natural light & ventilation (10). The evaluator is deterministic by
  design: the LLM never decides compliance or quality. Component
  weights are hand-picked; we pin them with the evaluator tests and
  will re-tune if the real-API eval shows the loop stops too early or
  too late.

- **Brief parser refuses to silently guess.** If a critical field
  (currently just `bedrooms`) is missing from both the text and the
  LLM's structured output, it goes into a `missing_fields` list that
  the UI should surface to the user as a question. This is the
  "never silently patch LLM output" CLAUDE.md rule, applied to the
  parser rather than the designer.

- **Designer schema-failure retry is bounded to one.** On
  `ValidationError` the prompt is re-sent with the error appended; a
  second failure is a `DesignerError` for the loop to count as an
  LLM error. Two consecutive LLM errors trigger the library fallback.
  This prevents infinite-loop spending when a model is simply too
  weak for the task.

- **Opening heuristics, not a solver.** A real door/window placement
  solver is interesting but out of scope for the MVP. The current
  heuristics (entrance at front, interior doors onto passages, windows
  on longest exterior walls, bathroom ventilators) hit the main rule
  checks and leave room for the user to refine in the 2D editor.

- **30-brief eval is the quality gate, not the unit tests.** Tests
  cover correctness of each piece; `eval_briefs` measures the end-to-end
  behaviour the user actually cares about. Running against the mock LLM
  passes 30/30 in one round each (the mock is deterministic), which
  confirms the pipeline works but says nothing about model quality.
  Real numbers require setting `OPENAI_API_KEY` in `backend/.env`.

## Phase 5 — FastAPI backend

- **One error envelope everywhere.** `APIError` plus exception handlers
  for `HTTPException`, `RequestValidationError` and `ValidationError`
  all return `{error_code, message, details}`. Any raw FastAPI shape
  would leak through; wrapping them keeps the client contract single.

- **In-memory async job store, not Redis/RQ.** For the MVP a dict +
  `asyncio.Queue` per job + `asyncio.to_thread` for the (blocking)
  `run_loop` call is enough. Jobs die with the process, which is fine
  for a demo. Upgrade path: swap the in-process store for Redis
  Streams and run the loop in a worker (RQ or Arq); the API surface
  (`store().create`, `start_job`, `iter_events`, `GET /jobs/{id}`,
  `GET /jobs/{id}/events`) stays the same.

- **SSE over WebSockets.** The round log is one-way server-to-client
  and small; SSE does it with no extra protocol. FastAPI's
  `StreamingResponse` carries `text/event-stream` with no middleware.
  Reconsider if we add bi-directional editing (the editor itself is
  live-check, not multi-user, so WS is still overkill).

- **Per-IP rate limiter in process memory.** 5 generates per 60 s
  guards Groq credits during the demo. Not a fortress — resets on
  restart, doesn't survive multi-instance. Move to Redis + token bucket
  only when we deploy more than one backend.

- **DI for the LLM factory.** Tests call `set_llm_factory` to swap in
  MockLLM; production uses `default_llm()`. Avoids monkey-patching
  module globals inside tests, and keeps the real-vs-mock decision in
  one place.

- **Rooms-only JSON on the wire too.** The API accepts/returns the
  full Plan schema (walls + openings included) but `/plans/generate`'s
  output goes through the loop's wall regenerator and opening placer,
  so clients can always trust that walls match the rooms they see.
  `/plans/regenerate-walls` exists as an explicit "fix up this plan"
  endpoint for the editor.

- **Projects: SQLite + SQLAlchemy sync, no auth.** A project is a name
  + brief + list of PlanVersions. Every PUT with a `plan` pushes a new
  version (simple history). Auth lands only when the MVP leaves the
  classroom.

- **`/plans/nl-edit` and `/plans/export/pdf` are 501 stubs.** Phase 8
  and Phase 9 respectively. Shaped and documented in OpenAPI so the
  frontend can wire the buttons now and return a sensible error until
  the real implementation lands.

- **`B008` ignored in ruff.** FastAPI's `Depends()` in parameter
  defaults is the idiomatic pattern; ruff's warning doesn't apply.

## Phase 6 — frontend first screens

- **Vite + React 18 + TS strict + Tailwind + Zustand + react-konva.**
  No Next.js — the app is a single-page editor, SSR buys nothing.
  Zustand over Redux: one file, no boilerplate, perfect for a small
  team FYP.

- **Plan types generated from the backend schema.** `scripts/gen-types.mjs`
  reads `docs/plan.schema.json` (written by the backend's
  `export_schema` script) and emits `src/types/plan.ts`. The one file
  that drifts most across backend changes (Plan/Room/Wall) is kept in
  lockstep by a one-liner `npm run gen:types`. API-layer
  request/response shapes (`Brief`, `Plot`, `Finding`, etc.) are
  hand-written in `src/types/api.ts` because they're smaller and
  change less.

- **Vite dev proxy for `/api`.** Instead of hard-coding
  `http://localhost:8000` in the client, everything hits `/api/*` and
  Vite forwards to port 8000 in dev. No CORS branches in the UI code;
  the production bundle can point to whatever host the backend ends
  up on by changing one proxy target.

- **Single store, no Redux Toolkit.** `useStore` holds brief text,
  parsed brief, plot, generation state (jobId/log/final/error), the
  current plan + report, and the current highlight. Components read
  slices with `useStore((s) => s.x)` for tight re-renders.

- **Text and form stay in sync via `/briefs/parse`.** Typing in the
  textarea debounces 600 ms then calls the parser; the structured
  form writes back into the same `brief` slice. Missing fields get a
  red asterisk — we never guess them silently (CLAUDE.md rule).

- **Rooms-only canvas renderer.** The canvas draws rooms (filled by
  type-colour), walls (thickness as stroke width, exterior darker),
  doors (swing arc), windows (triple-line), ventilators (dashed
  line), plot boundary, and a north arrow. Setback hatching will land
  when Phase 7 editing arrives; for the read-only view the issues
  panel already names setback failures.

- **SSE for job progress, not polling.** `EventSource` with a tiny
  wrapper (`src/api/sse.ts`). One subscription per job; we close it
  on `done`. `Cancel` just closes the stream — the backend keeps
  running (same round budget) but the UI stops listening.

- **Click a finding to highlight affected rooms/walls.** The
  `ComplianceList` reads `affected` from the Finding and pushes it
  into the store; `PlanCanvas` reads it back as `Set<string>` via
  `useMemo` and draws stroked outlines on matching rooms/walls. Click
  the finding again or pick another to toggle.

- **Default LLM = MockLLM-with-library-responder, not blank MockLLM.**
  Phase 4 shipped a no-responder MockLLM as the default when
  `OPENAI_API_KEY` wasn't set, which crashed the live API on the first
  parse call. Phase 6 fixes `default_llm()` to wire in the library
  responder so the frontend works out of the box without a key.
  Tests already injected their own mock, so behaviour there is
  unchanged.

- **ESLint 9 flat config + Prettier.** Flat config is the current
  standard; the old `.eslintrc.cjs` would need a plugin shim. One
  rule tweaked: `react-refresh/only-export-components` off because
  the bar is noisy on shared util modules.

## Phase 7 — 2D editor (one interface, no modes)

- **One canvas, both audiences.** CLAUDE.md forbids a mode switch.
  `PlanCanvas` handles select / drag / resize / add / delete directly;
  precision inputs live in the right `Inspector` on the same screen.
  No "advanced view" tab, no "pro mode" toggle — just progressive
  disclosure via the Inspector's collapsible More sections.

- **Wall regeneration server-side, debounced after commit.** Walls are
  derived from room edges by Shapely with collinear-overlap merging;
  that algorithm is non-trivial (~70 LoC) and already correct in
  Python. A client-side port would create a second source of truth
  that could drift. Instead, after each commit we debounce 400 ms,
  POST `/plans/regenerate-walls` with the new rooms, and the server
  returns the canonical walls + openings. The compliance report comes
  from a chained `/plans/check` on the same debounce. During the drag
  itself we hide walls so cursor feedback stays local.

- **Commit-based history.** Every drag/resize/add/delete/rename/retype
  ends with one `store.commit(plan)`. In-flight drag positions live in
  component state, never in the store — history would thrash otherwise.
  Undo/redo stacks are plain `Plan[]` with a `HISTORY_MAX = 50` cap.

- **Ft-in parser accepts the real-world forms.** `"12'6"`, `"12.5"`,
  `"12-6"`, `"12 ft 6 in"`, `"36in"`, `"36\""` — see
  `src/lib/ftin.test.ts` for the full table. On blur we re-format back
  to the canonical `12'6"` so the user sees exactly what the model
  has.

- **Snap: 6-inch grid + neighbour edges + plot boundary.** 4-inch
  tolerance (0.33 ft) for neighbour snap; falls back to grid otherwise.
  Resizes refuse to go below 2 ft per side. All logic in
  `lib/edit.ts`, fully unit-tested — the editor itself just wires
  pointer positions through `snapMoveRect` / `snapResizeRect`.

- **View toggles are view-only.** `grid`, `dimensions`, `labels`,
  `setbacks` (visual hatching lands with Phase 8), `furniture` (Phase
  8) and `snap` live in the View menu. None of them change *what* the
  user can do — only what they see. That keeps "one interface" honest.

- **Click-to-highlight remains in the store.** Clicking a finding in
  the compliance panel still writes `highlightedAffected` into the
  store; canvas room outlines pick it up with no extra wiring.
  Additionally, rooms with active failing findings get a red (legal)
  or amber (advice) outline by default — same logic, different source.

- **No extra frontend-wall engine, no client-side rule checker.** The
  backend is the single source of truth. The frontend is a view over
  the plan JSON with a debounced sync. This is Phase 5's API contract
  in action — if we ever move to multiplayer editing, this design is
  what makes it possible.

- **Vitest for the pure logic**, no component-level DOM tests. The
  canvas is react-konva and headless-friendly only with extra setup;
  the value is in the pure functions (ft-in parse, snap math, store
  mutations). 30 tests there are worth more than 3 brittle DOM tests.

- **Save/load uses Phase 5 `/projects`.** `SaveLoadMenu` calls plain
  fetch — the typed `api` client doesn't cover projects yet (Phase 8
  cleanup). Each save with a `plan` pushes a new PlanVersion; `Open…`
  loads the latest version into the canvas.

## Phase 8 — AI inside the editor

- **NL edit returns either a plan or a question — never a guess.** The
  LLM speaks the same rooms-only JSON as the Phase-4 designer, but the
  prompt gives it a second valid output: `{"ask": "..."}` for ambiguous
  instructions. A response that mixes both prefers the concrete edit.
  Schema failure is handled with ONE self-repair retry; a second
  failure surfaces to the user as an error — we never silently patch.

- **Walls regenerate after every NL edit on the server.** Same as
  Phase 7 — the backend is the single source of truth for wall
  topology. The candidate plan comes back with walls + openings
  already recomputed by `regenerate_walls` + `place_default_openings`,
  then the rule engine runs on it. The user sees both plan and report
  before accepting.

- **Pending edit is a store slice, not a mode.** The canvas renders
  the current plan plus a ghost overlay of the proposed rooms
  (teal/red/added-fill), with a floating banner for Accept / Reject.
  Accept pushes the current plan onto the undo stack and swaps —
  Phase-7 undo works exactly as before. Reject drops the proposal and
  keeps the plan untouched. Nothing about the editor's input flow
  changes based on whether a pending edit exists; this stays
  **one interface, no modes**.

- **Explain is bounded to rule facts.** The explain prompt feeds the
  LLM only the finding's YAML-derived fields (rule id, title, clause,
  measured, limit, unit, fix hint, provisional). The system prompt
  says the explanation may NOT claim pass/fail — the engine has
  already decided. We also append the "provisional" footer in the
  user's chosen language (en / Urdu / Roman Urdu) even if the LLM
  forgot. This keeps the explanation grounded and defensible.

- **Suggest fixes verifies before showing.** Each proposal comes back
  from the LLM as a full rooms list; we re-assemble the plan, run
  the rule engine, and keep the proposal only if (a) the specific
  finding's rule flips to `pass` AND (b) it does not introduce a new
  failing bylaw-error that was passing before. A proposal that fixes
  the issue but breaks a legal requirement is hidden. If nothing
  survives verification, the UI tells the user how many came back,
  honestly.

- **Guardrails.** Instruction length capped at 1000 characters
  (`MAX_INSTRUCTION_CHARS`), and each NL path has its own `max_tokens`
  (2048 for edit/suggest, 400 for explain) to keep cost predictable.
  Every call logs instruction + token in/out + outcome; the frontend
  keeps a bounded 20-turn log in the store.

- **Tests use MockLLM with canned responses, not a real model.** The
  flow under test is everything *around* the LLM: schema validation,
  diff generation, engine verification, clarify / error paths. Real
  prompt quality is a separate concern we tune with Groq offline.

- **10 sample instructions.** See `docs/nl_edit_examples.md`, generated
  by `app/scripts/run_nl_edit_samples.py`. 8 accepted, 1 clarify, 1
  graceful error.

## Phase 9 — 3D view + PDF export

- **PDF via matplotlib's `PdfPages`.** matplotlib was already a backend
  dep (Phase 1's `render_plan.py`); reusing it avoids adding reportlab
  for one feature. Three pages: scaled 2D plan with title block,
  compliance report with provisional badges and clause references, and
  an optional 3D snapshot the frontend sends as base64 PNG. Every page
  carries the "Pre-design aid — not an approved drawing" stamp
  (CLAUDE.md non-negotiable).

- **`matplotlib.use("Agg", force=True)` before any `pyplot` import.**
  On Windows + Python 3.13, matplotlib's default backend tries to
  attach to a GUI thread and crashes under uvicorn / TestClient. The
  Agg backend is headless and renders straight to the PDF buffer.

- **3D scene built from the same plan JSON — no second data model.**
  `src/lib/scene3d.ts` walks each room's rectangle, emits a floor
  slab, and carves the four edges into solid wall segments by
  subtracting opening intervals. Door openings go full-height (0 to
  wallHeight with a header at DOOR_HEIGHT_FT), windows leave a sill
  under and a header over. That keeps the 3D view a pure *view* of
  the plan — no re-sync, no drift.

- **Three camera modes, one Canvas.** `orbit` is the default (aerial
  3/4 view), `cutaway` clips walls at 4 ft so you can see furniture
  layout, `street` is a 55 mm-ish FOV at eye level in front of the
  gate. OrbitControls stays mounted — switching modes just updates
  the camera. "No modes" still holds because this is a view toggle,
  not a mode toggle — editing works in 2D only; 3D is for looking.

- **`gl.preserveDrawingBuffer: true` so PDF export can grab a snapshot.**
  `window.__naqshaSnapshot` is installed by Scene3D whenever it's
  mounted; TopBar's Export calls it only when the canvasView is 3D or
  split. The export endpoint strips `data:image/png;base64,` prefixes
  before decoding.

- **three.js chunked out via `React.lazy`.** The 2D-only path never
  loads the ~900 KB r3f + drei + three bundle. Hitting the "3D" or
  "Split" toggle for the first time triggers a dynamic `import()` and
  shows a "Loading 3D view…" placeholder. First-time load is sub-2s
  on a modern laptop; subsequent switches are instant.

- **Furniture is intentionally crude.** Low-poly axis-aligned boxes
  per room type (`FURNITURE` map in `scene3d.ts`). A toggle hides
  them. The MVP goal is "give the user a sense of scale", not an
  interior designer. Furniture does NOT enter the rules engine.

- **DXF export: stub only.** `/plans/export/dxf` returns 501 with a
  pointer here. The plan if we build it: use `ezdxf` on the backend,
  emit one layer per room (POLYLINE closed), one layer for walls
  (LINE), and one for openings (dimensioned POINT). ezdxf handles
  the DXF ASCII format — no need to write our own writer. Add a
  Pydantic switch for DXF version (AC1021 = AutoCAD 2007 is the
  conservative default). Not built for the FYP MVP.

## Phase 10 — demo-ready

- **Demo mode flag.** `NAQSHA_DEMO_MODE=1` makes `/plans/generate`
  look in `backend/demo_cache/` before touching the LLM. Keyword +
  facing matching, not byte equality, so a slightly reworded brief
  still hits the cache. Falls through to the live loop on miss.
  Script: `app.scripts.build_demo_cache` pre-renders 5 briefs with the
  library responder. Not a UI mode — the user never sees it toggled.

- **`/plans/check` from 700 ms to ~100 ms.** cProfile showed 90 % of
  the time in `regenerate_walls`, called 27 times per request (once
  per check that touches geometry via `ensure_walls`). Two fixes:
  1) `load_rules` now memoises by directory — YAMLs don't change at
     runtime.
  2) `check_plan` regenerates walls ONCE up front when `plan.walls` is
     None; downstream `ensure_walls` becomes a no-op. The library
     plans load without walls (they're generated), which is what made
     this a hot path.

- **Rate limits on every AI endpoint.** `/plans/generate` (5/60 s)
  stays as-is; `/plans/nl-edit`, `/plans/explain-finding`,
  `/plans/suggest-fixes` share a new `ai_limiter` (30/60 s per IP).
  Numbers chosen for the FYP demo audience, not a hardened posture.

- **CORS from env.** Local-dev origins stay hard-coded; production
  adds `NAQSHA_CORS_ORIGINS=https://my-space.hf.space,...`. A value of
  `*` opens the API and drops `allow_credentials` (browsers reject
  `*` + credentials).

- **ErrorBoundary + Toasts.** Every uncaught React error surfaces as
  a friendly card ("Something went wrong.") with a reload button and
  a collapsed technical-details section — never a raw stack trace.
  The toast stack lives in the Zustand store so any component can
  `pushToast` without new context plumbing.

- **One-command Windows launcher.** `scripts\dev.ps1` creates the
  venv and runs `npm install` on first use, then spawns two
  PowerShell windows (backend + frontend). `-DemoMode` flips the
  demo flag.

- **Dockerfiles + Compose.** One backend image (python:3.11-slim +
  GEOS + SQLite volume), one frontend image (node build stage →
  nginx with a templated reverse-proxy to `$BACKEND_URL`). Compose
  wires them with `NAQSHA_DEMO_MODE=1` by default so a fresh `up`
  works without any secrets. HF Spaces guide in `docs/deployment.md`.

- **Documentation rewrite.** README now has the architecture
  diagram, the full monorepo layout, "add a rule" and "add a library
  plan" walkthroughs, and the LLM-provider swap instructions.
  `docs/fyp_report_notes.md` is the bridge between the code and the
  thesis chapters — in particular the explicit justification for
  dropping the HouseGAN++ / HouseDiffusion training direction in
  favour of LLM-with-retrieval.

- **Edge-case tests.** `tests/test_edge_cases.py` covers tiny
  plots, 6-bedrooms-on-5-marla briefs, corner plots with two road
  sides, LLM timeout → 502 envelope, rapid-fire `/plans/check` (no
  shared state bleed), empty-rooms plans, and the 300 ms
  `/plans/check` perf budget.

## Pre-demo upgrade (2026-12-17) — investor demo build

Built in priority order so the top items would be finished even if time
ran out. Every item was verified by building the frontend and
screenshotting it in a headless browser in demo mode (no API key).

1. **Circulation bug (30/30 eval briefs failed
   `advice.circulation_reachable_from_entrance`).** The check was right;
   the *door placer* was wrong. `geometry/openings.py` skipped the inner
   door of whichever room held the entrance door (so the drawing room was
   sealed off), only ever put doors from a room *to a passage*, never
   linked passages to each other or rooms to the sehan, and could give an
   attached bath a door to the lobby. New logic: attached baths open to
   their bedroom; every room opens to a hub (lobby / lounge / dining /
   sehan); then a connectivity-repair pass adds the cheapest legal door
   (hubs first, bedrooms last, never through baths/stores, never a pair
   banned by the `rooms_not_door_adjacent` YAML rules — a unit test keeps
   that list in sync with the YAML) until every room is reachable. The
   2-bed rear-kitchen template boxed the kitchen in behind bedrooms; it now
   sits on the east wall beside the TV lounge. Result: 30/30 → **0/30**;
   kitchen-next-to-bath warnings 6/30 → 0/30 as a side effect. Demo cache
   rebuilt. Known residue: in template B, Bedroom 2 is reached through
   Bedroom 1 (allowed by the check, flagged here for the team).

2. **Guided flow + new UI.** Landing hero (big prompt box, three one-click
   demo cards), animated "AI is designing" view (stages advance on a timer
   *and* on real SSE events; held for ≥3.2 s so a cached answer still shows
   the pipeline), stepper Brief → Generate → Edit & Export, lucide icons,
   collapsible left panel with an icon rail. Still **one interface, no
   modes** — the left rail is panels, not a mode switch. Fonts are
   self-hosted (`@fontsource`) so the demo works offline.

3. **Compliance scorecard.** Score dial (deterministic `score_plan`, now
   also returned by `/plans/check` so it updates live while editing),
   Legal vs Advice split, pass / warn / fail counts (fail = verified rule at
   error level; warn = provisional or minor). Clicking a finding dims the
   plan and makes the affected rooms glow, in 2D and 3D.

4. **PKR cost + area schedule.** `app/estimate/` + `POST /plans/estimate`.
   Rates live in `backend/app/estimate/rates_lahore.yaml` with the sources
   they came from and an "indicative, not a BOQ" disclaimer; UI tiers
   Economy / Standard / Premium plus an editable rate per sq ft. Area
   schedule shows ft-in, sq ft, % of plot, coverage and FAR; the limits are
   **read from the YAML rules** and marked Provisional when unverified — no
   bylaw numbers are typed anywhere in this code. Two area bases are kept
   deliberately distinct: *covered area* (rule-engine basis, excludes car
   porch) and *built-up area* (costing basis, includes the roofed porch).

5. **Three variants.** `POST /plans/variants`: A = the design-loop plan,
   B/C = nearest *geometrically distinct* library layouts adapted to the
   plot (a relabelled room is not a new layout), mirrored base as fallback.
   Same deterministic pipeline for all, so it works offline. Compared side
   by side (score, covered area, coverage, cost, issues); ★ marks the best
   value only where "better" is unambiguous (coverage gets no star).

6. **3D.** Furniture sets per room type (beds with headboards and pillows,
   wardrobes, sofas + rug, dining set, kitchen counters + fridge, WC /
   basin, car, charpai and planters in the sehan, trees on the lawn), all
   clipped to their room. Procedural floor materials by room type (wood,
   marble, ceramic, porcelain, concrete, brick paving, grass) drawn on a
   canvas — no image downloads. "Fly around" cinematic orbit; road and
   boundary wall for context. Removed drei `<Environment preset>` because
   it fetched an HDR from a CDN (offline demo would lose lighting).

7. **Multi-page PDF.** Cover (KPI tiles + plan thumbnail + big stamp), 2D
   plan, area schedule, cost & materials, compliance, optional 3D snapshot.
   Every page carries the "Pre-design aid — not an approved drawing" stamp.

8. **Read-only share links.** New `share_links` table (token pinned to one
   plan *version*, so later edits don't change what the investor sees).
   `POST /projects/{id}/share`, `GET /share/{token}`; frontend opens
   `/?share=TOKEN` with editing tools hidden and the live re-check off.

### Bugs found while verifying (pre-existing)

- **Demo cache never matched on text**: the frontend never sent
  `brief.raw_text`, so the cache matched on facing alone (a south-facing
  prayer-room brief got the plain 3-bed plan). Fixed in the new generate
  flow. Landing cards have their own `card_*.json` cache entries keyed on
  their full text.
- **PDF export 500** for any project name with a non-Latin-1 character
  (an em dash, or any Urdu name) — `Content-Disposition` is latin-1. Now
  sends an ASCII fallback plus RFC 5987 `filename*=UTF-8''…`. (Urdu text
  inside the PDF still renders with the default font; see limitations.)
- **Live re-check looped forever**: the derived walls/openings write-back
  counted as a plan change, so `/plans/check` fired every 400 ms and the 3D
  scene rebuilt twice a second. Now skipped for the derived write-back.
- Save no longer uses a blocking `window.prompt`; it uses the project name
  from the top bar.

### Known limitations (honest list for Q&A)

- Cost and material quantities are indicative thumb rules; published
  per-sq-ft quantity rules differ 3–4× between sources.
- Variants B/C come from the 15-plan library, so there are only five
  distinct layouts to choose from.
- All LDA numeric limits (setbacks, coverage, FAR, height) are still
  Provisional; the library plans fail the provisional front/rear setbacks.
- PDF uses matplotlib's default font, which has no Urdu glyphs.
- Share links work wherever the server is reachable (same machine / LAN
  for a laptop demo).

## Demo overhaul (17 Dec 2026, evening)

Feedback after the first run-through: plans looked unrealistic, the canvas
could not really adjust rooms, the UI did not show off. Changes:

- **Realistic library** (`app/scripts/generate_library.py`). Five new base
  layouts for 25×45: 5 ft open front strip + 4 ft rear yard (the provisional
  setbacks now pass), 10×17 ft car porch, 4 ft stair, realistic room sizes.
  A 25×45 plot cannot fit three habitable bedrooms *and* a drawing room on
  one floor with setbacks, so the ground floor has two bedrooms (three with a
  front guest bedroom instead of a drawing room). Landing cards changed to
  match; demo cache rebuilt. **Decision:** realistic 2-bed ground floors over
  cramped 3-bed ones; multi-storey is the real answer (data model supports
  floors, UI does not yet).
- **Windows avoid party walls.** Side walls on the plot boundary are shared
  with neighbours in a Lahore row; windows/ventilators now prefer front, rear
  and sehan walls and use a side wall only as a last resort.
- **Retrieval honours "sehan".** `features_from_brief` ignored
  `needs_sehan` (pre-existing bug), so every card got the same layout.
- **2D plan drawn as a drawing.** Poché walls (9"/4.5"), floor finishes,
  road band, lawn/yard, stair treads, door leaves and swings, windows,
  dimension lines, setback lines. Doors/windows are hidden while the derived
  walls are stale (`lib/wallSig.ts`) instead of drawn in the wrong place.
- **Furniture is data.** `plan.furniture` (already in the schema) is filled
  on load (`lib/furniture.ts`), drawn in 2D and 3D from the same items, and
  editable: catalogue, drag, rotate (R), duplicate, delete, auto-furnish.
  Furniture is a visual aid; no compliance rule reads it.
- **Editing.** Dragging a room edge moves the *shared wall*: rooms on the
  other side resize with it (refused below 3 ft). Dropping a room on another
  swaps them. Furniture follows its room.
- **Present screen** (stepper step 4): full-screen showcase for clients and
  investors. Not a mode — same plan, same checks, different layout.
- Renamed advice rule title to "Drawing room and TV lounge should each have
  an exterior window" (it always checked both types).

### Known limitations (updated)

- Cost and material quantities are indicative thumb rules.
- Ground floor only in the UI; three bedrooms need a front guest room.
- The TV lounge in the "family" layout is an inner room with no exterior
  window — flagged honestly as an advice point (real houses use a skylight).
- All LDA numeric limits are still Provisional (`verified: false`).
- The PDF plan page still uses the simpler coloured-box drawing (no
  furniture); PDF font has no Urdu glyphs.
- Share links work wherever the server is reachable.

## Plan editor tools (17 Dec 2026, night)

- **Zoom and pan** on the 2D plan: mouse wheel zooms around the cursor
  (50–600 %), dragging empty ground pans, a plain click there still clears
  the selection. +/−/0 keys and a bottom-right toolbar (−, %, +, Fit).
- **Measure tool** (button or M): two clicks show a dashed line and the
  distance in ft-in; snaps to 6″ when snap is on. A transparent overlay takes
  the clicks so measuring never moves a room. Esc ends it.
- **PNG export** of the 2D plan at 2× resolution with a footer band carrying
  the plot summary and "Pre-design aid — not an approved drawing" (rule 9).
- Looked at a single-file prototype ("PlanPilot") for ideas. Borrowed the
  zoom bar, measure tool and image export. Did **not** take its compliance
  logic (hard-coded placeholder numbers in JS — breaks rules 1–3) or its
  generator (slices the plot into rectangles; no porch, stair or lawn).
