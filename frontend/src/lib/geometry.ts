// Geometry helpers used by the canvas renderer.
import type { Plan } from '@/types/plan';

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export function roomBounds(outer: { x: number; y: number }[]): Rect {
  const xs = outer.map((p) => p.x);
  const ys = outer.map((p) => p.y);
  const x = Math.min(...xs);
  const y = Math.min(...ys);
  return { x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y };
}

export function roomArea(outer: { x: number; y: number }[]): number {
  // Shoelace, decimal feet squared.
  let s = 0;
  for (let i = 0; i < outer.length; i += 1) {
    const a = outer[i];
    const b = outer[(i + 1) % outer.length];
    s += a.x * b.y - b.x * a.y;
  }
  return Math.abs(s) / 2;
}

export function wallMidpoint(w: {
  a: { x: number; y: number };
  b: { x: number; y: number };
}) {
  return { x: (w.a.x + w.b.x) / 2, y: (w.a.y + w.b.y) / 2 };
}

export function wallAngleDeg(w: {
  a: { x: number; y: number };
  b: { x: number; y: number };
}) {
  return (Math.atan2(w.b.y - w.a.y, w.b.x - w.a.x) * 180) / Math.PI;
}

export function wallLength(w: {
  a: { x: number; y: number };
  b: { x: number; y: number };
}) {
  const dx = w.b.x - w.a.x;
  const dy = w.b.y - w.a.y;
  return Math.hypot(dx, dy);
}

// Return the (x, y) of the opening centre along the wall.
export function openingCentre(
  wall: { a: { x: number; y: number }; b: { x: number; y: number } },
  offsetFt: number,
  widthFt: number,
) {
  const len = wallLength(wall);
  if (len <= 0) return wallMidpoint(wall);
  const t = (offsetFt + widthFt / 2) / len;
  return {
    x: wall.a.x + (wall.b.x - wall.a.x) * t,
    y: wall.a.y + (wall.b.y - wall.a.y) * t,
  };
}

export function fitScale(plot: { width_ft: number; depth_ft: number }, box: Rect, pad = 32) {
  const sx = (box.w - pad * 2) / plot.width_ft;
  const sy = (box.h - pad * 2) / plot.depth_ft;
  return Math.max(0.1, Math.min(sx, sy));
}

export function rooms(plan: Plan) {
  return plan.floors.flatMap((f) => f.rooms ?? []);
}

export function walls(plan: Plan) {
  return plan.walls ?? [];
}

export function openings(plan: Plan) {
  return plan.openings ?? [];
}
