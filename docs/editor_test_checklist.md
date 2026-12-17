# 2D Editor — manual test checklist

Run the backend and frontend together:

```powershell
# Terminal 1
cd E:\naqsa-ai\backend; .\.venv\Scripts\Activate.ps1
uvicorn app.api.main:app --reload --port 8000

# Terminal 2
cd E:\naqsa-ai\frontend
npm run dev
```

Open <http://localhost:5173>. The whole app is **one screen with no mode
switch** — both checklists below run on the same page.

---

## Checklist A — "Homeowner" flow (simple-by-default)

Everything here uses mouse + canvas only. No typed numbers.

- [ ] Type a brief ("5 marla south 3 bed with drawing room and car porch")
      in the left text box. The structured form updates within 600 ms.
- [ ] Click **Generate plan**. The log scrolls round-by-round; final plan
      renders in the centre canvas; compliance panel on the left fills in.
- [ ] Click a room. It gets a teal outline and four edge handles. The
      right Inspector shows the room's name, type, x/y/w/d.
- [ ] Drag the room with the mouse. A snap-to-neighbour kicks in when
      a side approaches another room's edge. Release the mouse → compliance
      panel re-checks within ~400 ms and issue outlines on the canvas
      refresh.
- [ ] Drag a corner/edge handle to resize. The same 6-inch grid snap
      applies.
- [ ] Press **Ctrl+Z** (or click Undo). The move/resize reverts.
      **Ctrl+Y** / **Ctrl+Shift+Z** redoes it.
- [ ] Drag a room type from the palette (top of the right panel, e.g.
      "store") onto empty space in the canvas. A new 10×10 ft room appears.
- [ ] Select that new room, press **Delete**. The room is gone.
- [ ] Click an issue in the Legal section. The affected room gets a
      teal outline on the canvas. Click again to clear.
- [ ] Toggle **Dimensions** off in the View menu. Numbers disappear on
      every room. Toggle it back on.

## Checklist B — "Architect" flow (precision on demand)

Everything here uses the Inspector / keyboard, on the same screen.

- [ ] Load a library plan from the left panel (any `lib_*` entry).
- [ ] Select a room. In the right Inspector:
      - [ ] Type `12'6` into `width`. Press Enter. The room resizes to
            exactly 12 ft 6 in. `"12.5"`, `"12-6"`, and `"12 ft 6 in"`
            also parse correctly.
      - [ ] Type `4-3` into `x`. The room moves. Compliance re-checks.
      - [ ] Change the room **type** dropdown from `bedroom` to
            `master_bedroom`. The fill colour updates.
      - [ ] Rename the room via the Name field. It updates on the canvas.
      - [ ] Open the collapsible **Attached to** section. Choose another
            room. If the type is `attached_bath` this makes semantic sense.
- [ ] Click a wall. The Inspector shows `thickness_ft` as ft-in and a
      list of openings on that wall.
- [ ] Click a door or window. The Inspector shows type, width, height,
      sill, offset along wall. Edit the width — the swing arc / glyph
      updates. Change the opening type from door → window.
- [ ] Click **Remove opening** in the Inspector. The opening is gone.
- [ ] Toggle **Snap** off in the View menu. Drag a room — it now moves
      pixel-smooth. Toggle snap back on; the 6-inch grid returns.
- [ ] Change the plot `width` in the Brief form (e.g. 24 ft). Canvas
      refits. The rule engine fires a geometry failure if rooms now
      poke outside.
- [ ] Click **Save as…** in the top bar. Enter a name. The "Unsaved
      changes" chip clears. Open the project list via **Open…** and
      reload the same project — plan and name come back unchanged.
- [ ] Modify a room, then click **Save**. Reload the project; the
      modification is preserved (new PlanVersion).

## Passing criterion

Both checklists complete **without switching any mode** or tab. The
single canvas handles drag / resize / add / delete; the single Inspector
on the right handles typed precision. The compliance report updates live
through the same code path in both cases.
