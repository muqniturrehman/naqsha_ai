# 04 — Risks and Questions

## Top 8 technical risks

1. **LDA regulation values are not reliably public in machine-readable form.**
   *Impact*: the deterministic checker is only as useful as its numbers. Wrong setbacks give users a false "pass".
   *Mitigation*: ship every bylaw rule as `verified: false` with a `TODO clause` field; the UI shows those as "Provisional". Keep a single spreadsheet in `/docs/lda_clause_tracker.md` listing each rule, who verified it, the clause number and the page. No rule flips to `verified: true` without a page citation in that tracker.

2. **LLM returns geometry that is almost — but not quite — valid (overlapping rooms, non-simple polygons, openings that run off the wall).**
   *Impact*: invalid plans crash the renderer or waste a loop round.
   *Mitigation*: Pydantic's strict schema catches shape errors; a second geometric validator (`backend/geometry/validate.py`) catches polygon self-intersection, overlaps > tolerance, openings outside wall extents. Both run before the checker. Failure messages go back to the LLM as repair hints once per round, and the round counter does **not** advance on schema failures (budget of 2 schema retries per round).

3. **Run time blows past 2 minutes.**
   *Impact*: unusable for the demo; users abandon.
   *Mitigation*: hard deadline in `LoopState`; `score` node checks remaining time and routes to `fallback_library` if < 15 s. Target ≤ 4 rounds on average by investing in a good system prompt and 2 well-chosen few-shots. Measure per-round wall-clock in SSE events to catch regressions.

4. **Shapely topology edge cases (three-way corners, zero-length edges after snapping, floating-point drift).**
   *Impact*: wall regenerator produces phantom slots or orphan walls; checker reports confusing errors.
   *Mitigation*: a `SNAP_FT = 0.0417` (0.5 inch) tolerance, applied once up front via `shapely.set_precision`. Property-based tests (Hypothesis) on `regenerate_walls` with random polygons.

5. **"Natural-language edit" (POST /edit) silently changes more than the user asked.**
   *Impact*: trust loss; undo rage.
   *Mitigation*: the server diffs old vs new plan at the room / opening level and returns a `patch_summary`. Frontend shows the diff as a toast with Undo. If the diff touches rooms not named or implied by the instruction, the edit is rejected (one retry with the diff as feedback).

6. **Frontend state drift between the 2D canvas, the inspector and the 3D view.**
   *Impact*: inspector shows one dimension, canvas shows another.
   *Mitigation*: one Zustand store is the only source of truth; every view is a pure projection. No per-component local state for plan data. A dev-only invariant check in Zustand middleware recomputes wall lengths after every action and warns on mismatch.

7. **PDF export looks unprofessional / wrong scale.**
   *Impact*: users judge the whole product by the file they save.
   *Mitigation*: export in A4 with a fixed scale bar, explicit dimension strings on every room, the "Pre-design aid" stamp top + bottom, team + date footer. Golden-file test: render one library plan to PDF and assert page count + presence of stamp text.

8. **Dependency sprawl breaks Windows installs (Shapely GEOS binary wheel, Pydantic v2, LangGraph churn).**
   *Impact*: team member can't start the backend before a demo.
   *Mitigation*: pin exact versions in `pyproject.toml`. Document a single `python -m venv .venv ; .\.venv\Scripts\Activate.ps1 ; pip install -e backend` flow. CI (later) runs on `windows-latest` as well as Linux.

## Questions I need you (or compliance lead) to answer

> These are the blockers for flipping `verified: false` → `true` on bylaw rules, and the handful of product calls I can't make alone.

### LDA Building & Zoning Regulations 2019 (amended 2020) — per rule

1. **Front setback** on a 5 marla residential plot: is there a minimum, and is it the same for 25'×45' and 20'×56.25' plots? Clause?
2. **Rear setback** on 5 marla residential: minimum feet and clause?
3. **Side setbacks**: is zero-side allowed on both sides, one side only, or not at all for 5 marla? If one-side, which side?
4. **Ground coverage**: maximum percentage for 5 marla residential. Is covered open car porch counted?
5. **Floor Area Ratio (FAR)**: the figure for a residential 5 marla with ground + 1 (or ground + 2, if permitted)?
6. **Maximum height**: in feet, from plinth level. How is mumty counted?
7. **Mumty**: allowed footprint and height above the top slab?
8. **Boundary wall**: maximum height from road level / from plinth?
9. **Parking**: is on-plot parking mandatory for a 5 marla residence?
10. **Projections**: allowed balcony / chajja projection into the front setback?
11. **Does LDA require a specific front door setback from the plot corner** (e.g. not within X ft of a side boundary)?
12. **Is there an occupancy-based room count limit** (e.g. no more than N bedrooms on 5 marla)?

### Product decisions

13. **Who signs off a rule as `verified: true`?** The compliance lead alone, or a two-person review? I will encode this in the tracker.
14. **For the first demo, do we need multi-floor support in the editor, or only in the data model?** (The plan says data model yes, editor ground floor only; confirming.)
15. **Target browsers?** Chrome + Edge latest is my default; are we expected to support Safari?
16. **PDF language**: English only for MVP, or English + Urdu labels on rooms?
17. **Plan library** — do you have 3–5 approved plans we can hand-digitise as seeds, or should we author them from scratch?
18. **Natural-language brief**: do we need to accept Urdu / Roman Urdu for the MVP, or English only?

### Scope sanity checks I want to raise now

- The "privacy no direct sightline to neighbour window" rule is interesting but needs neighbour geometry we won't have. I plan to stub it as "no bedroom window within 3 ft of the side boundary" for the MVP and label it clearly. OK?
- "Kitchen not door-adjacent to drawing room" is a strong cultural rule in many Pakistani homes but not universal — I'll ship it as `severity: warning`, not `error`. OK?
