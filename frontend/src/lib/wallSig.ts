// Walls and openings are derived server-side from the room rectangles.
// After a room edit they are stale until the live check writes fresh ones
// back. We remember which room layout each walls array was derived from,
// so the canvas can hide stale doors/windows instead of drawing them in
// the wrong place.
import type { Plan } from '@/types/plan';
import { roomBounds } from './geometry';

const derivedFrom = new WeakMap<object, string>();

export function roomsSignature(plan: Plan): string {
  return plan.floors
    .flatMap((f) => f.rooms ?? [])
    .map((r) => {
      const b = roomBounds(r.polygon.outer);
      return `${r.id}:${b.x.toFixed(2)},${b.y.toFixed(2)},${b.w.toFixed(2)},${b.h.toFixed(2)}`;
    })
    .sort()
    .join('|');
}

/** Record that `plan.walls` matches the rooms of `source` (default: plan). */
export function registerWalls(plan: Plan, source: Plan = plan): Plan {
  if (plan.walls) derivedFrom.set(plan.walls, roomsSignature(source));
  return plan;
}

export function wallsFresh(plan: Plan): boolean {
  if (!plan.walls) return false;
  const sig = derivedFrom.get(plan.walls);
  return sig !== undefined && sig === roomsSignature(plan);
}
