# NL-edit — 10 sample instructions

Phase 8 exercise. Run against the library's first plan (5 marla, S-facing,
25 × 45 ft). The LLM is scripted with a canned response per case so the
result is deterministic and the honest outcomes are visible without
burning Groq tokens. Reproduce with:

```powershell
cd E:\naqsa-ai\backend
.\.venv\Scripts\python.exe -X utf8 -m app.scripts.run_nl_edit_samples
```

## Summary

| # | Instruction | Outcome | Modified | Added | Removed | Legal fails after |
|---|---|---|---|---|---|---|
| 1 | "make the kitchen bigger" | edit | 2 | 0 | 0 | 2 |
| 2 | "rename Bedroom 1 to Kids Room" | edit | 1 | 0 | 0 | 2 |
| 3 | "turn the store into a prayer room" | edit | 1 | 0 | 0 | 2 |
| 4 | "make the master bath a bit smaller" | edit | 2 | 0 | 0 | 2 |
| 5 | "add a store under the stairs" | edit | 1 | 1 | 0 | 2 |
| 6 | "kitchen ko lounge se door karo" | edit | 3 | 0 | 0 | 3 |
| 7 | "make the bedroom bigger" | clarify | 0 | 0 | 0 | n/a |
| 8 | "make the kitchen huge" | error | 0 | 0 | 0 | n/a |
| 9 | "move drawing room next to the gate" | edit | 2 | 0 | 0 | 2 |
| 10 | "remove the dining room, I'll eat in the TV lounge" | edit | 1 | 0 | 1 | 3 |

**8/10 produced a candidate edit, 1/10 asked a clarifying question
instead of guessing, 1/10 was rejected gracefully** because the mock
tried to push a room outside the plot — the engine refused on the
retry too and surfaced a plain message rather than silently patching.

The library plan starts with 2 failing legal findings; the "Legal fails
after" column shows how many legal findings each proposed plan has, so
a case that makes things worse is visible.

---

## Case detail

### 1. "make the kitchen bigger"
Kitchen gains 2 ft to the left; Dining loses 2 ft on the right.

- `~` Dining: 8.0×10.0 → 6.0×10.0 ft
- `~` Kitchen: 9.0×10.0 → 11.0×10.0 ft
- legal after: 2 failing, 1 advice

### 2. "rename Bedroom 1 to Kids Room"
Name-only change; geometry untouched.

- `~` Kids Room (same rect): 12.0×9.0 → 12.0×9.0 ft
- legal after: 2 failing, 1 advice

### 3. "turn the store into a prayer room"
Type + name swap. Prayer Room is the new, more appropriate label.

- `~` Prayer Room: 8.0×6.0 → 8.0×6.0 ft
- legal after: 2 failing, 1 advice

### 4. "make the master bath a bit smaller"
Bath shrinks on its north edge; master bedroom grows to keep the
geometry contiguous. Mock-driven artifact: the mock keeps the master
bedroom's `x2` at 15 ft, making it an exaggerated 3×12. A real LLM
would propose a less aggressive trim; the point here is that the
engine accepts the (valid) proposal and re-checks it.

- `~` Master Bedroom: 13.0×12.0 → 3.0×12.0 ft
- `~` Master Bath: 13.0×5.0 → 10.0×5.0 ft
- legal after: 2 failing, 3 advice

### 5. "add a store under the stairs"
New 4×3 ft store in the freed corner; Common Bath shortens 4 ft on
the left to make room.

- `~` Common Bath: 8.0×6.0 → 4.0×6.0 ft
- `+` Under-stair Store (store) 4.0×3.0 ft at (0.0, 22.0)
- legal after: 2 failing, 2 advice

### 6. "kitchen ko lounge se door karo"
Roman Urdu — "move the kitchen away from the lounge". Three rooms
shift. The mock made this edit worse for compliance (3 legal fails
after vs 2 before); the user would see this on the canvas and reject.

- `~` Dining: 8.0×10.0 → 10.0×10.0 ft
- `~` Kitchen: 9.0×10.0 → 7.0×6.0 ft
- `~` TV Lounge: 9.0×6.0 → 9.0×10.0 ft
- legal after: 3 failing, 1 advice

### 7. "make the bedroom bigger"
Ambiguous — the plan has two bedrooms + a master bedroom. Model
returned `{"ask": "There are two bedrooms plus a master bedroom.
Which one should I enlarge?"}`. The UI shows the question; the plan
is untouched.

### 8. "make the kitchen huge"
Mock returned a plan with the kitchen's `y2` at 999 (outside the
45 ft plot). The engine rejected both attempts and surfaced:

> `LLM output failed validation twice: room #5 'Kitchen' is outside the
> plot (16.0,12.0)-(25.0,999.0) vs plot 25.0x45.0`

The user sees an error banner; the current plan stays in place.

### 9. "move drawing room next to the gate"
Drawing Room and Car Porch swap sides along the front. Same areas,
new positions — the diff shows both as "modified" even though the
dimensions didn't change.

- `~` Car Porch: 10.0×12.0 → 10.0×12.0 ft
- `~` Drawing Room: 15.0×12.0 → 15.0×12.0 ft
- legal after: 2 failing, 1 advice

### 10. "remove the dining room, I'll eat in the TV lounge"
Dining removed; TV Lounge expands west by 8 ft. 3 legal fails after
(one more than before) — the new TV Lounge now fails a window /
natural-light check the Dining was exempt from. The user can preview
this and reject if they care.

- `-` Dining
- `~` TV Lounge: 9.0×6.0 → 17.0×6.0 ft
- legal after: 3 failing, 1 advice

---

## Honest limitations

- **Real-LLM runs not included.** Groq (llama-3.3-70b) is the default
  production provider but we don't burn tokens from this doc — every
  sample above uses the deterministic mock. For a real-model smoke
  test, remove `OPENAI_API_KEY` sentinel in `.env` and hit
  `/plans/nl-edit` through the UI; the same accept/reject flow still
  applies.
- **Each proposal is a complete rooms list.** The LLM can't surgically
  patch one room — it must re-emit the whole list. This is the same
  constraint the designer prompt has in Phase 4, and it's why the
  responses in cases like #9 flag the two moved rooms as "modified"
  even when only their origin changed.
- **Walls regenerate server-side after the edit.** Whatever rooms the
  LLM emits, our `regenerate_walls` + `place_default_openings` run
  before the rule engine does. That is the single source of truth for
  wall geometry, same as every other write path.
- **Compliance stays deterministic.** `apply_nl_edit` returns the
  candidate plan and its report; the UI shows both to the user; the
  user accepts or rejects. The LLM never decides compliance.
