# Investor demo — click path (about 4 minutes)

Start: `.\scripts\dev.ps1 -DemoMode` → open http://localhost:5173.
Demo mode serves cached plans for the three landing cards, so it works with
no API key and no internet. Browser at 100 % zoom, window ≥ 1366 px wide.

1. **Landing.** "Describe your home…" One line on the problem: a naqsha for a
   5-marla plot, checked against LDA rules, in minutes instead of weeks.
2. **Click "Family home, 3 bed".** The *AI is designing* view walks through
   brief → references → draft → LDA checks → scoring.
3. **Scorecard (left).** Score dial, Legal vs Advice split. Point out: *the
   AI drafts, but every rule is checked by deterministic code*, and unconfirmed
   bylaw values are shown as **Provisional**, never invented.
4. **Click "Minimum front setback".** The drawing room glows on the plan.
   Click **Explain** for a plain-language reason (English / Roman Urdu / Urdu;
   needs an API key, otherwise skip).
5. **Edit live.** Drag a room or its edge; the score and checks update.
6. **Areas** tab: ft-in sizes, % of plot, coverage and FAR against the rule
   limits. **Cost** tab: switch Economy → Premium, type a custom rate.
7. **Variants** (top bar): three layouts side by side; "Use this variant".
8. **3D** → **Cutaway** (furniture + floor finishes) → **Fly around**.
9. **Export PDF** (from the 3D view to include a snapshot): cover, plan,
   area schedule, cost, compliance, all stamped *Pre-design aid*.
10. **Share** → copy the read-only link → open it in a new tab.

Fallbacks: if a card misbehaves, the other two cards are independent cache
entries. "Brief" in the stepper returns to the landing page.
Questions you may get: see "Known limitations" at the end of the pre-demo
section in `docs/decisions.md`.
