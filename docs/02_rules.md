# 02 — Rules

Rules are **data**. The checker is a dispatcher that reads YAML and calls the matching Python function in `backend/checks/`. Rules the team cannot personally verify against the LDA BZR 2019 (amended 2020) text get `verified: false` and a TODO. The UI shows those as **"Provisional"**.

## 1. YAML format

```yaml
# /rules/lda_5marla.yaml   (one file; may be split later)
- id: lda.front_setback_min_5marla
  title: Minimum front setback (5 marla residential)
  kind: bylaw                       # "bylaw" | "advice"
  applies_to:
    authority: LDA
    plot_size_marla: {min: 3, max: 5}
    use: residential
  check_type: setback_min           # name of a function in backend/checks/
  params:
    side: front                     # front | rear | left | right
    min_ft: 5.0                     # placeholder — confirm with LDA text
  unit: ft
  source_document: "LDA Building & Zoning Regulations 2019 (amended 2020)"
  clause: "TBD"                     # TODO: confirm exact clause
  interpretation_note: >
    Measured from the plot boundary at the road side to the nearest point of
    any built-up area (excluding boundary wall and open car porch roof slab,
    if open on three sides — confirm).
  verified: false                   # flip to true only after the team reads the clause
  severity: error                   # error | warning | info
  fix_hint: >
    Pull the front rooms back by (required - measured) feet, or shrink depth.
```

**Field rules**

- `id`: `authority.subject_short`. Namespaced so advice rules (`advice.*`) never collide with bylaw rules (`lda.*`).
- `kind: bylaw` means legally enforceable. `kind: advice` is best practice or cultural convention — it may still have `severity: error` if the team strongly disagrees with it, but the UI labels it **"Recommendation"**, not **"Bylaw"**.
- `applies_to` is matched before the check runs. Anything that doesn't match is skipped silently.
- `verified: false` → UI badge: **"Provisional — clause not confirmed"**.
- `fix_hint` is a template string; the checker fills `{required}`, `{measured}`, `{room_name}` etc.

## 2. Supported `check_type` list

All functions live in `backend/checks/`, are pure (take `Plan`, return `CheckResult`), and are registered in a dispatch dict so a YAML rule reaches them by name.

| `check_type` | Purpose |
|---|---|
| `setback_min` | Minimum distance from a named plot side to any built-up area. |
| `ground_coverage_max` | Covered area / plot area ≤ limit. |
| `far_max` | Total covered floor area / plot area ≤ limit (Floor Area Ratio). |
| `height_max` | Building height ≤ limit (from plinth). |
| `room_min_area` | Rooms of given types have ≥ min area (sq ft). |
| `room_min_width` | Rooms of given types have ≥ min clear width. |
| `room_has_exterior_window` | At least one window on an exterior wall of the room. |
| `room_window_area_ratio` | Window area / floor area ≥ ratio (natural light). |
| `room_ventilator_or_window` | For bathrooms, kitchens — at least one opening to outside air. |
| `rooms_not_adjacent` | No shared wall between two sets of room types. |
| `rooms_not_door_adjacent` | No door between two sets of room types. |
| `room_has_attached` | Room A (by type) has a direct opening to room B (by type). |
| `room_near_entrance` | Room reachable from the main entrance in ≤ N rooms traversed. |
| `overlap_none` | No two rooms' polygons overlap (beyond snap tolerance). |
| `inside_buildable_area` | All rooms lie inside (plot − setbacks). |
| `circulation_reachable` | Every room reachable from the main entrance via doors (graph). |
| `stair_min_width` | Stairs ≥ min clear width. |
| `parking_present` | At least one car porch / parking space of given dimensions. |
| `boundary_wall_height_max` | If modelled, boundary wall ≤ limit. |
| `privacy_no_direct_sightline` | Advisory: no window directly facing a neighbour's window within X ft (hard in MVP — may be stubbed). |

New check types are added by writing one function and one import; no core changes.

## 3. Starter rule list

### Bylaw rules — `verified: false` unless marked

> Values below are **placeholders**. Compliance lead to confirm against the LDA BZR 2019 (amended 2020) before `verified` flips to `true`.

1. `lda.front_setback_min_5marla` — front setback ≥ 5 ft (placeholder). `verified: false`.
2. `lda.rear_setback_min_5marla` — rear setback ≥ 4 ft (placeholder). `verified: false`.
3. `lda.side_setback_5marla` — side setbacks: 5 marla residential may be permitted zero-side (placeholder — confirm whether one or both sides). `verified: false`.
4. `lda.ground_coverage_max_5marla` — ground coverage ≤ 90% (placeholder). `verified: false`.
5. `lda.far_max_5marla` — FAR limit (placeholder — common figure 1.65–2.10). `verified: false`.
6. `lda.height_max_residential` — max height from plinth (placeholder, often ~38 ft for ground + 2). `verified: false`.
7. `lda.mumty_coverage_max` — mumty / stair cover area limit on roof (placeholder). `verified: false`.
8. `lda.boundary_wall_height_max` — boundary wall ≤ 7 ft (placeholder). `verified: false`.
9. `lda.parking_min_one_car` — at least one car parking space for a residential unit (placeholder). `verified: false`.
10. `lda.projection_over_road_max` — balcony / chajja projection into front setback (placeholder). `verified: false`.

### Advice rules — cultural + habitability conventions

11. `advice.kitchen_not_wall_adjacent_to_bath` — `rooms_not_adjacent` between `kitchen` and `{bathroom, attached_bath}`. **severity: warning**. *Reason: hygiene and water-line separation.*
12. `advice.master_bedroom_has_attached_bath` — `room_has_attached` from `master_bedroom` to `attached_bath`. **severity: error** (advice-error).
13. `advice.drawing_room_near_entrance` — `room_near_entrance(drawing_room, ≤ 1)` and reachable without crossing a bedroom. **severity: error**.
14. `advice.bedroom_has_exterior_window` — every `bedroom` / `master_bedroom` has at least one window on an exterior wall. **severity: error**.
15. `advice.kitchen_has_exterior_opening` — kitchen has at least one window or ventilator to outside air. **severity: error**.
16. `advice.bathroom_has_ventilator` — every bathroom has a ventilator or window. **severity: error**.
17. `advice.no_bedroom_door_into_kitchen` — `rooms_not_door_adjacent({bedroom, master_bedroom}, {kitchen})`. **severity: warning**.
18. `advice.min_passage_width` — any `lobby` has clear width ≥ 3.0 ft. **severity: warning**.
19. `advice.kitchen_not_door_adjacent_to_drawing` — `rooms_not_door_adjacent({kitchen}, {drawing_room})` (odours reach guests). **severity: warning**.
20. `advice.car_porch_on_road_side` — the `car_porch` touches the road side of the plot. **severity: error**.
21. `advice.prayer_room_not_adjacent_to_bath` — if `prayer_room` exists, it does not share a wall with any `bathroom`. **severity: warning**.
22. `advice.privacy_bedroom_not_opposite_entrance` — no `bedroom` door directly faces the main entrance door within 10 ft. **severity: info**.

Two more we will likely add after the first user test: a "daylight factor" minimum per bedroom (sum of window area ≥ 10% floor area) and a "sehan access" rule for ground floor (when a courtyard exists, kitchen and dining should both touch it).
