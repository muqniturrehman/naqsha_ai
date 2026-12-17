# Plan Library

`Plan` JSON files for a 25 × 45 ft (5 marla) plot.  Used as:

- few-shot examples for the LLM (Phase 2+),
- fallback plans when the LLM is unavailable (Phase 3 `adapt_to_plot`),
- fixtures for the geometry, checker and retrieval tests.

All coordinates are in **decimal feet**, origin at the plot's **front-left**
(road at `y = 0`, `+x` to the right).  Room polygons are **counter-clockwise**.

Two families of files:

- `sample_*.json` — five hand-written plans used by Phase 1/2 tests.  The
  two `_clean` samples pair with per-sample test fixtures that add
  realistic openings; `_overlap`, `_outside` and `_kitchen_bath` are
  deliberately broken fixtures for the checker.
- `lib_*.json` — 15 **team-drawn synthetic examples** emitted by
  `python -m app.scripts.generate_library` from three base layouts (A:
  east-wall kitchen; B: with sehan; C: 2-bed compact rear-kitchen) crossed
  with four facings, plus two feature variants (servant quarter, prayer
  room).  They are the retrieval/adaptation corpus.  Regenerate at any
  time — UUIDs are deterministic and the hand-drawn samples are not
  touched.

## Sample index

| File | Status | What it demonstrates / expected problems |
|---|---|---|
| `sample_01_clean.json` | clean | 3-bed layout, master bath attached, drawing room next to entrance, kitchen separate from any bathroom. 12 rooms, fills the plot (1125 sq ft). No overlaps, nothing outside. |
| `sample_02_clean.json` | clean | Variant with an open courtyard (sehan). East-facing. TV lounge, separate dining, kitchen on the sehan. 12 rooms, fills the plot. |
| `sample_03_overlap.json` | **broken** | `Kitchen` at (0,12)-(10,22) and `Bedroom` at (5,15)-(20,25) overlap by **5 × 7 = 35 sq ft**. Tests `rooms_overlap`. |
| `sample_04_outside.json` | **broken** | `Bedroom` at (20,40)-(30,50) extends past the plot's `x = 25` and `y = 45`. Only a 5×5 corner (25 sq ft) is inside; **75 sq ft is outside the plot**. Tests `is_room_inside_plot`. |
| `sample_05_kitchen_bath.json` | **broken** | `Kitchen` at (0,12)-(10,22) shares a **10 ft** wall with `Bath` at (10,12)-(17,22). Additionally, `Enclosed Bedroom` at (8,22)-(17,32) has **all four edges shared** with neighbouring rooms, so it has **zero exterior walls**. Tests `shared_edge_length` and the wall regenerator's exterior/interior classification. |

## Expected geometry facts (sanity list)

The tests in `backend/tests/test_samples.py` assert these; keep this list and
the tests in sync.

- `sample_01_clean.json`: 12 rooms; all inside plot; every pair-wise overlap is 0; rooms fill the plot (1125 sq ft); `attached_bath` shares an edge with `master_bedroom`.
- `sample_02_clean.json`: 12 rooms incl. one `open_courtyard`; all inside plot; no overlaps.
- `sample_03_overlap.json`: at least one room pair with overlap ≈ 35 sq ft.
- `sample_04_outside.json`: at least one room fails `is_room_inside_plot`; its area outside the plot ≈ 75 sq ft.
- `sample_05_kitchen_bath.json`: kitchen-bathroom shared edge length ≈ 10 ft; the enclosed bedroom has 0 exterior walls after `regenerate_walls`.

## Expected rule-engine findings (Phase 2)

The tests in `backend/tests/test_samples_compliance.py` assert these.
Verified-only legal compliance corresponds to `is_legally_compliant`;
strict legal compliance (including provisional LDA rules) is
`is_legally_compliant_including_provisional`.

| Sample | Openings fixture | Verified bylaws | Strict bylaws | Advice failures |
|---|---|---|---|---|
| `sample_01_clean` | `add_standard_openings_sample_01` | **pass** (overlap + inside-plot) | **fail** (front / rear setback — provisional, because the layout fills the plot edge-to-edge) | **none** |
| `sample_02_clean` | `add_standard_openings_sample_02` | **pass** | **fail** (same provisional setbacks) | `advice.kitchen_not_wall_adjacent_to_bath` (kitchen shares a 7-ft wall with the master bath) and `advice.min_bedroom_width` (Bedroom 2 is 7 ft wide) |
| `sample_03_overlap` | — (none; kept broken) | **fail** `lda.rooms_do_not_overlap` | fail (as above) | multiple — no openings so habitability rules cascade; the engine still verifies `lda.rooms_inside_plot_5marla` passes |
| `sample_04_outside` | — | **fail** `lda.rooms_inside_plot_5marla` | fail | multiple, same reason |
| `sample_05_kitchen_bath` | — | **pass** (geometry is otherwise valid) | fail (provisional setbacks) | `advice.kitchen_not_wall_adjacent_to_bath` AND `advice.bedroom_has_exterior_window` (the enclosed bedroom has no exterior wall at all, so no window placement can satisfy it) |

Run the engine on any sample to see the full report:

```powershell
cd E:\naqsa-ai\backend
.\.venv\Scripts\Activate.ps1
$env:PYTHONIOENCODING = "utf-8"
python -m app.scripts.check_plan ..\plan_library\sample_05_kitchen_bath.json
```

## Adding a new sample

1. Pick an unused prefix for the plan id (e.g. `06000000-...` for sample 06).
2. Give each room an id `0600000N-...` where `N` is hex 1..n.
3. Keep polygons CCW.  Shapely accepts both orderings, but CCW is the convention.
4. Update this README with the sample's expected properties.
5. Add assertions in `tests/test_samples.py`.
