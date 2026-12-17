// Right-panel Inspector. Shows the typed, precise properties of whatever
// is currently selected on the canvas. Same screen as the drag/resize
// path — "precision on demand" per CLAUDE.md.
import { useState } from 'react';
import { useStore } from '@/state/store';
import type { Plan, RoomType, Opening, Wall } from '@/types/plan';
import { FtInInput } from './FtInInput';
import {
  getRoomRect,
  renameRoom,
  setRoomType,
  updateRoomRect,
} from '@/lib/edit';
import { rooms as planRooms, walls as planWalls, wallLength } from '@/lib/geometry';
import { roomColor } from '@/lib/roomColors';
import { ftToFtIn, sqFt } from '@/lib/format';

const ROOM_TYPES: RoomType[] = [
  'bedroom', 'master_bedroom', 'bathroom', 'attached_bath',
  'kitchen', 'drawing_room', 'dining', 'tv_lounge', 'car_porch',
  'lawn', 'store', 'servant_quarter', 'stair', 'lobby', 'laundry',
  'open_courtyard', 'prayer_room', 'other',
];

export function Inspector() {
  const plan = useStore((s) => s.plan);
  const selection = useStore((s) => s.editor.selection);

  if (!plan || !selection) {
    return (
      <div className="space-y-2 text-xs">
        <div className="label">Inspector</div>
        <p className="text-ink-muted">
          Select a room, wall, or opening on the plan to edit its properties.
          You can also drag rooms to move and drag edges to resize — no mode
          to switch.
        </p>
      </div>
    );
  }

  if (selection.kind === 'room') {
    return <RoomInspector plan={plan} roomId={selection.id} />;
  }
  if (selection.kind === 'wall') {
    return <WallInspector plan={plan} wallId={selection.id} />;
  }
  if (selection.kind === 'opening') {
    return <OpeningInspector plan={plan} openingId={selection.id} />;
  }
  return <div className="text-xs text-ink-muted">Nothing to edit.</div>;
}

// ---------- Room ----------

function RoomInspector({ plan, roomId }: { plan: Plan; roomId: string }) {
  const commit = useStore((s) => s.commit);
  const room = planRooms(plan).find((r) => r.id === roomId);
  if (!room) return <div className="text-xs text-fail">Room not found.</div>;
  const rect = getRoomRect(plan, roomId)!;
  const col = roomColor(room.type);

  return (
    <div className="space-y-3 text-xs">
      <div className="flex items-center gap-2">
        <span
          className="inline-block h-3 w-3 rounded-sm"
          style={{ background: col.fill, border: `1px solid ${col.border}` }}
        />
        <div className="label !text-[11px]">Room</div>
      </div>

      <div className="space-y-1">
        <div className="label">Name</div>
        <input
          className="input"
          value={room.name}
          onChange={(e) => commit(renameRoom(plan, roomId, e.target.value))}
        />
      </div>

      <div className="space-y-1">
        <div className="label">Type</div>
        <select
          className="input"
          value={room.type}
          onChange={(e) => commit(setRoomType(plan, roomId, e.target.value as RoomType))}
        >
          {ROOM_TYPES.map((t) => (
            <option key={t} value={t}>
              {t.replace('_', ' ')}
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <Labeled label="x">
          <FtInInput
            value={rect.x}
            min={0}
            onChange={(v) => commit(updateRoomRect(plan, roomId, { ...rect, x: v }))}
          />
        </Labeled>
        <Labeled label="y">
          <FtInInput
            value={rect.y}
            min={0}
            onChange={(v) => commit(updateRoomRect(plan, roomId, { ...rect, y: v }))}
          />
        </Labeled>
        <Labeled label="width">
          <FtInInput
            value={rect.w}
            min={1}
            onChange={(v) => commit(updateRoomRect(plan, roomId, { ...rect, w: v }))}
          />
        </Labeled>
        <Labeled label="depth">
          <FtInInput
            value={rect.h}
            min={1}
            onChange={(v) => commit(updateRoomRect(plan, roomId, { ...rect, h: v }))}
          />
        </Labeled>
      </div>

      <div className="rounded border border-line bg-surface p-2 text-ink-muted">
        {ftToFtIn(rect.w)} × {ftToFtIn(rect.h)} · {sqFt(rect.w * rect.h)}
      </div>

      <More title="Attached to">
        <select
          className="input"
          value={room.attached_to ?? ''}
          onChange={(e) =>
            commit({
              ...plan,
              floors: plan.floors.map((f) => ({
                ...f,
                rooms: (f.rooms ?? []).map((r) =>
                  r.id === roomId ? { ...r, attached_to: e.target.value || undefined } : r,
                ),
              })),
            })
          }
        >
          <option value="">(none)</option>
          {planRooms(plan)
            .filter((r) => r.id !== roomId)
            .map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
        </select>
        <p className="mt-1 text-[11px] text-ink-muted">
          Use for attached baths pointing at their bedroom.
        </p>
      </More>
    </div>
  );
}

// ---------- Wall ----------

function WallInspector({ plan, wallId }: { plan: Plan; wallId: string }) {
  const commit = useStore((s) => s.commit);
  const wall: Wall | undefined = planWalls(plan).find((w) => w.id === wallId);
  if (!wall) return <div className="text-xs text-fail">Wall not found.</div>;
  const length = wallLength(wall);
  const openingsOnWall = (plan.openings ?? []).filter((o) => o.wall_id === wallId);

  return (
    <div className="space-y-3 text-xs">
      <div className="label">Wall</div>
      <div className="rounded border border-line bg-surface p-2 text-ink-muted">
        Length: {ftToFtIn(length)} ·{' '}
        <span className="font-medium text-ink">{wall.exterior ? 'exterior' : 'interior'}</span>
      </div>
      <Labeled label="Thickness">
        <FtInInput
          value={wall.thickness_ft ?? 0.75}
          min={0.25}
          max={2}
          onChange={(v) =>
            commit({
              ...plan,
              walls: (plan.walls ?? []).map((w) =>
                w.id === wallId ? { ...w, thickness_ft: v } : w,
              ),
            })
          }
        />
      </Labeled>

      <div>
        <div className="label">Openings on this wall</div>
        {openingsOnWall.length === 0 ? (
          <div className="text-ink-muted">No openings.</div>
        ) : (
          <ul className="space-y-0.5">
            {openingsOnWall.map((o) => (
              <li key={o.id} className="flex justify-between">
                <span className="font-medium">{o.kind}</span>
                <span className="text-ink-muted">
                  w {ftToFtIn(o.width_ft)}, at {ftToFtIn(o.offset_ft)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

// ---------- Opening ----------

function OpeningInspector({ plan, openingId }: { plan: Plan; openingId: string }) {
  const commit = useStore((s) => s.commit);
  const opening: Opening | undefined = (plan.openings ?? []).find((o) => o.id === openingId);
  if (!opening) return <div className="text-xs text-fail">Opening not found.</div>;
  const wall = (plan.walls ?? []).find((w) => w.id === opening.wall_id);
  const length = wall ? wallLength(wall) : 0;

  function patch(next: Partial<Opening>) {
    commit({
      ...plan,
      openings: (plan.openings ?? []).map((o) => (o.id === openingId ? { ...o, ...next } : o)),
    });
  }

  function remove() {
    commit({ ...plan, openings: (plan.openings ?? []).filter((o) => o.id !== openingId) });
  }

  return (
    <div className="space-y-3 text-xs">
      <div className="label">Opening</div>

      <div className="space-y-1">
        <div className="label">Type</div>
        <select
          className="input"
          value={opening.kind}
          onChange={(e) => patch({ kind: e.target.value as Opening['kind'] })}
        >
          <option value="door">Door</option>
          <option value="window">Window</option>
          <option value="ventilator">Ventilator</option>
          <option value="opening">Open opening</option>
        </select>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <Labeled label="Width">
          <FtInInput value={opening.width_ft} min={1} onChange={(v) => patch({ width_ft: v })} />
        </Labeled>
        <Labeled label="Height">
          <FtInInput value={opening.height_ft} min={1} onChange={(v) => patch({ height_ft: v })} />
        </Labeled>
        <Labeled label="Sill">
          <FtInInput value={opening.sill_ft ?? 0} min={0} onChange={(v) => patch({ sill_ft: v })} />
        </Labeled>
        <Labeled label="Offset along wall">
          <FtInInput
            value={opening.offset_ft}
            min={0}
            max={Math.max(0, length - opening.width_ft)}
            onChange={(v) => patch({ offset_ft: v })}
          />
        </Labeled>
      </div>

      {opening.kind === 'door' && (
        <div className="space-y-1">
          <div className="label">Swing</div>
          <select
            className="input"
            value={opening.swing ?? 'none'}
            onChange={(e) => patch({ swing: e.target.value as Opening['swing'] })}
          >
            <option value="left">Left</option>
            <option value="right">Right</option>
            <option value="double">Double</option>
            <option value="sliding">Sliding</option>
            <option value="none">None</option>
          </select>
        </div>
      )}

      <div className="rounded border border-line bg-surface p-2 text-ink-muted">
        {wall ? `On a ${wall.exterior ? 'exterior' : 'interior'} wall, ${ftToFtIn(length)} long` : 'wall gone'}
        {opening.offset_ft + opening.width_ft > length + 0.01 && (
          <div className="mt-1 text-fail">Opening no longer fits its wall — adjust offset or width.</div>
        )}
      </div>

      <button className="btn w-full text-fail" onClick={remove}>
        Remove opening
      </button>
    </div>
  );
}

// ---------- Primitives ----------

function Labeled({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="label mb-1">{label}</div>
      {children}
    </div>
  );
}

function More({ title, children }: { title: string; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded border border-line">
      <button
        className="flex w-full items-center justify-between px-2 py-1 text-ink hover:bg-surface-hover"
        onClick={() => setOpen((v) => !v)}
      >
        <span className="font-medium">{title}</span>
        <span className="text-ink-muted">{open ? '−' : '+'}</span>
      </button>
      {open && <div className="border-t border-line p-2">{children}</div>}
    </div>
  );
}
