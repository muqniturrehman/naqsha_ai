# Eval results — circulation fix (pre-demo refresh)

**Last run:** 2026-12-17, MOCK LLM (no API key) — numbers describe the loop + geometry + rule-engine pipeline, not model quality.

## What changed vs the Phase 10 run

| Metric | Phase 10 | Now |
| --- | --- | --- |
| `advice.circulation_reachable_from_entrance` failing | **30/30** | **0/30** |
| `advice.kitchen_not_wall_adjacent_to_bath` failing | 6/30 | 0/30 |
| Hard-rule pass rate | 30/30 | 30/30 |
| Score mean | 92.7 | 94.1 |

**Root cause** (not in the check — the check was right):
1. `geometry/openings.py` skipped the interior door for whichever room held the entrance door, so the drawing room was sealed off from the rest of the house.
2. Interior doors were only placed from a room *to a passage* (lobby / lounge / dining). Passages were never linked to each other, rooms never opened onto the sehan, and attached baths could get a door to the lobby instead of their bedroom.
3. The 2-bed "rear kitchen" library template boxed the kitchen in behind the bedrooms, so it could only be reached through a bedroom.

**Fix:** attached baths open to their bedroom; every room opens onto a hub (passage or sehan); then a connectivity-repair pass adds the cheapest legal door (via hubs first, bedrooms last, never through baths/stores, never a pair banned by the `rooms_not_door_adjacent` YAML rules) until every room is reachable. Template C now puts the kitchen on the east wall beside the TV lounge. Regression tests: `backend/tests/test_circulation_fix.py`.

---


**Source:** MOCK LLM — no OPENAI_API_KEY was set when this eval ran, so the mock responder was used. The mock always returns the nearest library plan for the brief, so these numbers describe the **loop + geometry + rule-engine pipeline**, not real model quality. To get real numbers, set OPENAI_API_KEY in backend/.env and re-run `python -m app.scripts.eval_briefs`.

**Briefs run:** 30   **Wall-clock:** 2.2 s

## Headline

- All hard rules pass: **30/30 (100%)**
- Hard pass within 2 rounds: **30/30 (100%)**  (target >= 80%)
- Fallback used: 0/30
- Score mean: 94.1  median: 94.3  p10: 91.4
- Duration p50: 0.1 s  p90: 0.1 s  (target p90 < 120 s)
- Tokens total — in: 43,320, out: 10,063; est. cost: $0.0000

## Most common failing rules

- `advice.min_bedroom_area` — failed in 14 briefs
- `advice.min_bedroom_width` — failed in 14 briefs

## Per-brief table

| Brief | Status | Hard | Rounds | Score | Time (s) | Fallback | Tokens in/out | Missing fields |
|---|---|---|---|---|---|---|---|---|
| brief_01_s_3bed_simple | ok | PASS | 1 | 93.8 | 0.1 | no | 1464/340 | - |
| brief_02_n_3bed_sehan | ok | PASS | 1 | 94.3 | 0.0 | no | 1460/340 | - |
| brief_03_e_2bed_compact | ok | PASS | 1 | 95.5 | 0.1 | no | 1371/312 | - |
| brief_04_w_3bed_servant | ok | PASS | 1 | 90.5 | 0.1 | no | 1492/340 | - |
| brief_05_s_3bed_prayer | ok | PASS | 1 | 91.4 | 0.0 | no | 1462/340 | - |
| brief_06_s_2bed_minimal | ok | PASS | 1 | 95.0 | 0.0 | no | 1367/312 | - |
| brief_07_n_4bed_dense | ok | PASS | 1 | 90.5 | 0.1 | no | 1455/340 | - |
| brief_08_e_3bed_lawn | ok | PASS | 1 | 90.5 | 0.1 | no | 1453/340 | - |
| brief_09_s_3bed_rumi_mix | ok | PASS | 1 | 93.8 | 0.1 | no | 1464/340 | - |
| brief_10_s_3bed_roman | ok | PASS | 1 | 96.7 | 0.1 | no | 1458/340 | bedrooms |
| brief_11_w_2bed_simple | ok | PASS | 1 | 95.5 | 0.0 | no | 1368/312 | - |
| brief_12_n_3bed_rumi | ok | PASS | 1 | 94.3 | 0.1 | no | 1457/340 | - |
| brief_13_s_3bed_notes | ok | PASS | 1 | 97.1 | 0.0 | no | 1468/340 | - |
| brief_14_e_2bed_servant | ok | PASS | 1 | 92.6 | 0.1 | no | 1371/312 | - |
| brief_15_s_3bed_openkitchen | ok | PASS | 1 | 93.8 | 0.1 | no | 1463/340 | - |
| brief_16_s_2bed_lawn | ok | PASS | 1 | 92.6 | 0.1 | no | 1366/312 | - |
| brief_17_n_3bed_two_attached | ok | PASS | 1 | 97.1 | 0.0 | no | 1459/340 | - |
| brief_18_w_3bed_compact | ok | PASS | 1 | 93.8 | 0.0 | no | 1455/340 | - |
| brief_19_s_3bed_sehan_prayer | ok | PASS | 1 | 92.1 | 0.1 | no | 1464/340 | - |
| brief_20_s_4bed_servant | ok | PASS | 1 | 94.3 | 0.1 | no | 1492/371 | - |
| brief_21_s_3bed_terse | ok | PASS | 1 | 97.1 | 0.1 | no | 1448/340 | - |
| brief_22_e_3bed_roman | ok | PASS | 1 | 97.1 | 0.1 | no | 1453/340 | bedrooms |
| brief_23_s_4bed_messy | ok | PASS | 1 | 94.3 | 0.1 | no | 1472/340 | - |
| brief_24_s_3bed_vague | ok | PASS | 1 | 92.1 | 0.1 | no | 1448/340 | - |
| brief_25_s_3bed_notes2 | ok | PASS | 1 | 97.1 | 0.1 | no | 1472/340 | - |
| brief_26_n_3bed_prayer | ok | PASS | 1 | 91.4 | 0.0 | no | 1453/340 | - |
| brief_27_w_3bed_sehan | ok | PASS | 1 | 94.3 | 0.0 | no | 1453/340 | - |
| brief_28_s_2bed_elderly | ok | PASS | 1 | 95.5 | 0.0 | no | 1386/312 | - |
| brief_29_n_3bed_lawn | ok | PASS | 1 | 91.4 | 0.0 | no | 1451/340 | - |
| brief_30_s_3bed_messy_mix | ok | PASS | 1 | 97.1 | 0.0 | no | 1475/340 | - |
