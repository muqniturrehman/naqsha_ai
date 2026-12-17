# Investor demo — click path (about 5 minutes)

Start: `.\scripts\dev.ps1 -DemoMode` → open http://localhost:5173.
Demo mode serves cached plans for the three landing cards, so it works with
no API key and no internet. Browser at 100 % zoom, window ≥ 1366 px wide.

1. **Landing.** "Describe your home…" One line on the problem: a naqsha for a
   5-marla plot, checked against LDA rules, in minutes instead of weeks.
2. **Click "Family home, 2 bed".** The *AI is designing* view walks through
   brief → references → draft → LDA checks → scoring.
3. **The plan.** Point at what makes it real: front lawn and back yard
   (setbacks), a car porch a car fits in, a stair to the roof, 9" outer walls,
   doors and windows, furniture in every room.
4. **Scorecard (left).** Score dial, Legal vs Advice split. *The AI drafts,
   but every rule is checked by deterministic code*; unconfirmed bylaw values
   show as **Provisional**, never invented. Click the open advice point
   ("…TV lounge should each have an exterior window"): the lounge glows on
   the plan. **Explain** needs an API key; otherwise skip.
5. **Edit live.**
   - Click the TV lounge, drag its right-hand green handle: the kitchen and
     store shrink with it — walls move like real walls. Score updates.
   - Drag the kitchen onto the store and drop: the two rooms **swap** and are
     re-furnished. Ctrl+Z undoes it.
   - **Furniture** tab (right): drag a sofa or plant into a room; select a
     piece, press **R** to rotate, Delete to remove.
   - Bottom-right of the plan: **scroll to zoom**, drag empty ground to pan,
     **Fit** to reset. Click **Measure** (or press M) and click two points —
     "the bedroom is 12 ft wide, measured live". **PNG** downloads the plan
     stamped "Pre-design aid — not an approved drawing".
6. **Areas** and **Cost** tabs (left rail): ft-in sizes, coverage, FAR;
   switch Economy → Premium.
7. **Variants** (top bar): three different layouts side by side; "Use this
   variant".
8. **3D** → **Cutaway** → **Fly around**: same furniture as the plan, stair
   steps, floor finishes.
9. **Present** (top bar, or step 4 in the stepper): the full-screen showcase —
   3D fly-around, plan, score, areas, cost, room schedule. Leave this on
   screen while you talk.
10. **Export PDF** and **Share** (read-only link) from the Present screen.

Fallbacks: if a card misbehaves, the other two cards are independent cache
entries. "Brief" in the stepper returns to the landing page.
Questions you may get: see "Known limitations" at the end of
`docs/decisions.md`.
