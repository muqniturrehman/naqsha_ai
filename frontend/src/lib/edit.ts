// Pure plan mutations used by the editor.
//
// Every function returns a new Plan — we never mutate the input, so the
// Zustand store can treat each edit as a fresh value and push one history
// entry per commit.
import type { Outer, Plan, Room, RoomType } from '@/types/plan';
import { roomBounds } from './geometry';
import { snapToGrid } from './ftin';

type Rect = { x: number; y: number; w: number; h: number };

function uid(): string {
  // Simple RFC4122 v4
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function rectToOuter(r: Rect): Outer {
  return [
    { x: r.x, y: r.y },
    { x: r.x + r.w, y: r.y },
    { x: r.x + r.w, y: r.y + r.h },
    { x: r.x, y: r.y + r.h },
  ];
}

export function getRoomRect(plan: Plan, roomId: string): Rect | null {
  for (const f of plan.floors) {
    for (const r of f.rooms ?? []) {
      if (r.id === roomId) return roomBounds(r.polygon.outer);
    }
  }
  return null;
}

export function updateRoomRect(plan: Plan, roomId: string, next: Rect): Plan {
  return {
    ...plan,
    floors: plan.floors.map((f) => ({
      ...f,
      rooms: (f.rooms ?? []).map((r) =>
        r.id === roomId
          ? { ...r, polygon: { ...r.polygon, outer: rectToOuter(next) } }
          : r,
      ),
    })),
    // Walls become stale after a move/resize — the caller should
    // schedule a regenerate-walls round-trip. We leave the current walls
    // in place so the canvas keeps rendering something while in flight.
  };
}

export function renameRoom(plan: Plan, roomId: string, name: string): Plan {
  return {
    ...plan,
    floors: plan.floors.map((f) => ({
      ...f,
      rooms: (f.rooms ?? []).map((r) => (r.id === roomId ? { ...r, name } : r)),
    })),
  };
}

export function setRoomType(plan: Plan, roomId: string, type: RoomType): Plan {
  return {
    ...plan,
    floors: plan.floors.map((f) => ({
      ...f,
      rooms: (f.rooms ?? []).map((r) => (r.id === roomId ? { ...r, type } : r)),
    })),
  };
}

export function addRoom(plan: Plan, type: RoomType, rect: Rect, name?: string): Plan {
  const room: Room = {
    id: uid(),
    type,
    name: name ?? defaultRoomName(type),
    polygon: { outer: rectToOuter(rect), holes: [] },
  };
  const first = plan.floors[0];
  if (!first) return plan;
  return {
    ...plan,
    floors: [
      { ...first, rooms: [...(first.rooms ?? []), room] },
      ...plan.floors.slice(1),
    ],
  };
}

export function deleteRoom(plan: Plan, roomId: string): Plan {
  return {
    ...plan,
    floors: plan.floors.map((f) => ({
      ...f,
      rooms: (f.rooms ?? []).filter((r) => r.id !== roomId),
    })),
    // Drop openings on walls that belonged only to this room.
    openings: (plan.openings ?? []).filter((o) => {
      const wall = (plan.walls ?? []).find((w) => w.id === o.wall_id);
      return wall ? !wall.room_ids.every((id) => id === roomId) : true;
    }),
  };
}

export function defaultRoomName(type: RoomType): string {
  const map: Record<string, string> = {
    bedroom: 'Bedroom',
    master_bedroom: 'Master Bedroom',
    bathroom: 'Bathroom',
    attached_bath: 'Attached Bath',
    kitchen: 'Kitchen',
    drawing_room: 'Drawing Room',
    dining: 'Dining',
    tv_lounge: 'TV Lounge',
    car_porch: 'Car Porch',
    lawn: 'Lawn',
    store: 'Store',
    servant_quarter: 'Servant Quarter',
    stair: 'Stair',
    lobby: 'Lobby',
    laundry: 'Laundry',
    open_courtyard: 'Sehan',
    prayer_room: 'Prayer Room',
    other: 'Room',
  };
  return map[type] ?? 'Room';
}

// ---------- Snap + constrain ----------

interface SnapCtx {
  plot: { width_ft: number; depth_ft: number };
  rooms: { id: string; rect: Rect }[];
  gridFt: number;
  excludeId?: string;
  tolerance?: number;
}

/** Snap a value to a list of candidates if within tolerance; else fall back to grid snap. */
function snap1(value: number, candidates: number[], tolerance: number, gridFt: number): number {
  let best: { c: number; d: number } | null = null;
  for (const c of candidates) {
    const d = Math.abs(c - value);
    if (d <= tolerance && (!best || d < best.d)) best = { c, d };
  }
  return best ? best.c : snapToGrid(value, gridFt);
}

/** Snap a move. Returns the new (x, y) for the top-left of rect. */
export function snapMoveRect(ctx: SnapCtx, rect: Rect): Rect {
  const tol = ctx.tolerance ?? 0.33; // 4 inches
  const xs: number[] = [0, ctx.plot.width_ft];
  const ys: number[] = [0, ctx.plot.depth_ft];
  for (const other of ctx.rooms) {
    if (other.id === ctx.excludeId) continue;
    xs.push(other.rect.x, other.rect.x + other.rect.w);
    ys.push(other.rect.y, other.rect.y + other.rect.h);
  }
  // Snap either the left edge or the right edge, pick whichever gets closer.
  const leftSnap = snap1(rect.x, xs, tol, ctx.gridFt);
  const rightSnap = snap1(rect.x + rect.w, xs, tol, ctx.gridFt) - rect.w;
  const nx = Math.abs(leftSnap - rect.x) <= Math.abs(rightSnap - rect.x) ? leftSnap : rightSnap;
  const topSnap = snap1(rect.y, ys, tol, ctx.gridFt);
  const bottomSnap = snap1(rect.y + rect.h, ys, tol, ctx.gridFt) - rect.h;
  const ny = Math.abs(topSnap - rect.y) <= Math.abs(bottomSnap - rect.y) ? topSnap : bottomSnap;
  // Clamp inside plot.
  const cx = Math.max(0, Math.min(ctx.plot.width_ft - rect.w, nx));
  const cy = Math.max(0, Math.min(ctx.plot.depth_ft - rect.h, ny));
  return { x: cx, y: cy, w: rect.w, h: rect.h };
}

/** Snap a resize. Grows/shrinks the rect by moving the given edge. */
export function snapResizeRect(
  ctx: SnapCtx,
  rect: Rect,
  edge: 'left' | 'right' | 'top' | 'bottom',
  pointerFt: { x: number; y: number },
): Rect {
  const tol = ctx.tolerance ?? 0.33;
  const xs: number[] = [0, ctx.plot.width_ft];
  const ys: number[] = [0, ctx.plot.depth_ft];
  for (const other of ctx.rooms) {
    if (other.id === ctx.excludeId) continue;
    xs.push(other.rect.x, other.rect.x + other.rect.w);
    ys.push(other.rect.y, other.rect.y + other.rect.h);
  }
  const MIN = 2.0; // 2 ft minimum per side
  let { x, y, w, h } = rect;
  if (edge === 'left') {
    const snapped = Math.max(0, Math.min(x + w - MIN, snap1(pointerFt.x, xs, tol, ctx.gridFt)));
    w = w + (x - snapped);
    x = snapped;
  } else if (edge === 'right') {
    const target = snap1(pointerFt.x, xs, tol, ctx.gridFt);
    w = Math.max(MIN, Math.min(ctx.plot.width_ft - x, target - x));
  } else if (edge === 'top') {
    const snapped = Math.max(0, Math.min(y + h - MIN, snap1(pointerFt.y, ys, tol, ctx.gridFt)));
    h = h + (y - snapped);
    y = snapped;
  } else {
    const target = snap1(pointerFt.y, ys, tol, ctx.gridFt);
    h = Math.max(MIN, Math.min(ctx.plot.depth_ft - y, target - y));
  }
  return { x, y, w, h };
}
