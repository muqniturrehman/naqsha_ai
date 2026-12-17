# 00 — Understanding

## Product in my own words

NaqshaAI is a web app that turns a short brief — a form, a sentence, or both — into a 2D floor plan for a 5 marla plot in Lahore (LDA jurisdiction), checked against the LDA Building & Zoning Regulations 2019 and against common Pakistani home conventions (kitchen not against a bathroom, drawing room near the gate, every bedroom gets an exterior window, etc.). An AI loop drafts the plan, a deterministic Shapely-based checker scores it, the LLM revises it, and the cycle repeats up to 10 times, aiming to finish in under two minutes. The user then opens the plan in one editor: they can drag rooms and type requests in plain language, or select any object and set exact ft-in values in an inspector; every edit re-runs the checker. The plan can be viewed in a simple 3D scene and exported as a PDF stamped "Pre-design aid — not an approved drawing".

**Users**: (1) Pakistani homeowners who want a plausible first draft to show a builder, and (2) junior draftsmen/architects who want a fast, bylaw-aware starting layout they can refine. Both see the same interface.

## One interface, no modes — how it shows up

The editor has a canvas (react-konva), a left room/library palette, a right inspector, and a bottom report strip. The inspector is always there; it is empty until something is selected. Natural-language commands live in a chat strip that edits the same JSON. Rough and precise edits are the same mutations on one `Plan` object.

### Three concrete examples

1. **Homeowner action — "make the drawing room a bit bigger"**: types it in the chat strip. The LLM emits a patch to the drawing room's polygon; the canvas animates the change; the checker re-runs; the report shows that setback and coverage are still within limits.
2. **Architect action — kitchen window exactly 4'-6" wide, 3'-0" from the corner, sill at 3'-6"**: selects the window on the canvas, opens the inspector, types `4-6`, `3-0`, `3-6`. The same mutation runs. No separate "pro editor" is opened.
3. **Both use — resize a bedroom**: the homeowner drags a corner handle on the canvas and reads "11'-6" × 12'-0" (138 sq ft)" in the inspector as they drag. The architect types `11-6` and `12-0` into the same inspector fields and gets a wall that snaps to 11'-6" × 12'-0" exactly. Same object, same undo stack, same re-check.
