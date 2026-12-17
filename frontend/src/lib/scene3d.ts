// Turn the plan JSON into a list of 3D primitives.
//
// Approach: for each room we emit a floor slab plus one wall per polygon
// edge. Each wall is then segmented around the openings that sit on it
// so we get a real door cutout (floor-to-header) and a window cutout
// (sill-to-header). Everything is axis-aligned for the MVP — rooms are
// rectangles in the current data model.
import type { Plan, Opening, Wall } from '@/types/plan';
import { roomBounds, rooms as planRooms } from './geometry';
import { roomColor } from './roomColors';

export const DEFAULT_WALL_HEIGHT_FT = 10;
export const WALL_THICKNESS_FT = 0.5;      // ~6" nominal
export const DOOR_HEIGHT_FT = 7;
export const WINDOW_SILL_FT = 3;
export const WINDOW_HEIGHT_FT = 4;

export interface WallBox {
  // Centre + full extents, axis-aligned.
  cx: number;          // in ft
  cy: number;
  cz: number;
  sx: number;          // size in ft
  sy: number;          // (height)
  sz: number;
  roomId: string;
  exterior: boolean;
}

export interface SlabBox {
  cx: number;
  cy: number;
  sx: number;         // width in ft
  sz: number;         // depth in ft
  color: string;
  roomId: string;
  name: string;
  type: string;
}

export interface FurnitureBox {
  cx: number;
  cy: number;
  cz: number;
  sx: number;
  sy: number;
  sz: number;
  color: string;
  roomId: string;
  kind: string;
}

export interface SceneData {
  slabs: SlabBox[];
  walls: WallBox[];
  furniture: FurnitureBox[];
  plotWidthFt: number;
  plotDepthFt: number;
}

// The four edges of an axis-aligned room, named by the compass position
// of the wall itself. In our coordinate system y is "deep into the plot",
// so "north" = far from the road, which is also the lowest-z edge if we
// put road at z=0, z increasing away from the road. We keep the plan's
// y-axis as the scene's +z axis so 2D (x, y) maps cleanly to 3D (x, z).

type EdgeName = 'south' | 'north' | 'west' | 'east';

interface Edge {
  name: EdgeName;
  axis: 'x' | 'z';          // which axis the wall runs along
  start: number;            // in ft along that axis
  end: number;              // start < end
  pos: number;              // the perpendicular ft coordinate
  exterior: boolean;
}

function roomEdges(
  rect: { x: number; y: number; w: number; h: number },
  plot: { width_ft: number; depth_ft: number },
): Edge[] {
  const { x, y, w, h } = rect;
  const EPS = 1e-6;
  return [
    {
      name: 'south', axis: 'x',
      start: x, end: x + w, pos: y,
      exterior: y < EPS,
    },
    {
      name: 'north', axis: 'x',
      start: x, end: x + w, pos: y + h,
      exterior: y + h > plot.depth_ft - EPS,
    },
    {
      name: 'west', axis: 'z',
      start: y, end: y + h, pos: x,
      exterior: x < EPS,
    },
    {
      name: 'east', axis: 'z',
      start: y, end: y + h, pos: x + w,
      exterior: x + w > plot.width_ft - EPS,
    },
  ];
}

interface WallSeg {
  // Along `edge.axis` between `aStart` and `aEnd`, with a vertical slab
  // from `bottomFt` to `topFt`.
  aStart: number;
  aEnd: number;
  bottomFt: number;
  topFt: number;
}

/**
 * Carve an edge-length range [0, length] into solid wall segments by
 * subtracting each opening's interval [offset, offset + width]. A door
 * leaves a full-height gap (start..end at floor), while a window leaves
 * a sill under and a header over.
 */
function carveEdge(
  edge: Edge,
  openings: Array<{ kind: string; offset_ft: number; width_ft: number }>,
  wallHeightFt: number,
): WallSeg[] {
  const totalLength = edge.end - edge.start;
  if (totalLength <= 0) return [];
  // Normalise to 0..length within the edge.
  const gaps = openings
    .filter((o) => o.kind === 'door' || o.kind === 'window' || o.kind === 'ventilator')
    .map((o) => ({
      kind: o.kind,
      a: Math.max(0, o.offset_ft),
      b: Math.min(totalLength, o.offset_ft + o.width_ft),
    }))
    .filter((g) => g.b > g.a)
    .sort((a, b) => a.a - b.a);

  const segments: WallSeg[] = [];
  let cursor = 0;
  for (const g of gaps) {
    if (g.a > cursor + 1e-6) {
      // Solid wall segment from cursor to g.a.
      segments.push({
        aStart: edge.start + cursor,
        aEnd: edge.start + g.a,
        bottomFt: 0,
        topFt: wallHeightFt,
      });
    }
    // The gap itself. For a door we skip entirely (full-height opening);
    // for a window we emit a sill below and a header above.
    if (g.kind === 'window' || g.kind === 'ventilator') {
      segments.push({
        aStart: edge.start + g.a,
        aEnd: edge.start + g.b,
        bottomFt: 0,
        topFt: WINDOW_SILL_FT,
      });
      segments.push({
        aStart: edge.start + g.a,
        aEnd: edge.start + g.b,
        bottomFt: WINDOW_SILL_FT + WINDOW_HEIGHT_FT,
        topFt: wallHeightFt,
      });
    } else {
      // Door: header above.
      segments.push({
        aStart: edge.start + g.a,
        aEnd: edge.start + g.b,
        bottomFt: DOOR_HEIGHT_FT,
        topFt: wallHeightFt,
      });
    }
    cursor = Math.max(cursor, g.b);
  }
  if (cursor < totalLength - 1e-6) {
    segments.push({
      aStart: edge.start + cursor,
      aEnd: edge.start + totalLength,
      bottomFt: 0,
      topFt: wallHeightFt,
    });
  }
  return segments;
}

/**
 * Pick all openings that lie on a given room edge. We match by checking
 * that the wall's endpoints coincide with the edge's endpoints — our
 * plan walls are generated server-side, so edges and walls share
 * coordinates up to float noise.
 */
function openingsOnEdge(
  roomEdge: Edge,
  plan: Plan,
): Array<{ kind: string; offset_ft: number; width_ft: number }> {
  const walls = plan.walls ?? [];
  const openings = plan.openings ?? [];
  const EPS = 0.1;

  const matched: Array<{ kind: string; offset_ft: number; width_ft: number }> = [];
  for (const o of openings) {
    const w = walls.find((x) => x.id === o.wall_id) as Wall | undefined;
    if (!w) continue;
    // Does this wall sit on this edge? Perpendicular coord must match,
    // and the wall's axis must match edge.axis.
    if (roomEdge.axis === 'x') {
      if (Math.abs(w.a.y - roomEdge.pos) > EPS) continue;
      if (Math.abs(w.b.y - roomEdge.pos) > EPS) continue;
      const wStart = Math.min(w.a.x, w.b.x);
      const wEnd = Math.max(w.a.x, w.b.x);
      if (wEnd < roomEdge.start - EPS || wStart > roomEdge.end + EPS) continue;
      // Convert opening's offset-along-wall to offset-along-edge.
      const edgeStartInWall = roomEdge.start - wStart;
      const localStart = edgeStartInWall + 0;      // along wall
      void localStart;
      const openingStartAlongEdge = (wStart + o.offset_ft) - roomEdge.start;
      matched.push({
        kind: o.kind as string,
        offset_ft: openingStartAlongEdge,
        width_ft: o.width_ft,
      });
    } else {
      if (Math.abs(w.a.x - roomEdge.pos) > EPS) continue;
      if (Math.abs(w.b.x - roomEdge.pos) > EPS) continue;
      const wStart = Math.min(w.a.y, w.b.y);
      const wEnd = Math.max(w.a.y, w.b.y);
      if (wEnd < roomEdge.start - EPS || wStart > roomEdge.end + EPS) continue;
      const openingStartAlongEdge = (wStart + o.offset_ft) - roomEdge.start;
      matched.push({
        kind: o.kind as string,
        offset_ft: openingStartAlongEdge,
        width_ft: o.width_ft,
      });
    }
  }
  return matched;
}

// ---------- Furniture presets ----------

interface FurnitureSpec {
  kind: string;
  color: string;
  wFt: number;                // width along room x
  dFt: number;                // depth along room z
  hFt: number;                // height
  anchor?: 'centre' | 'front' | 'back' | 'left' | 'right';
}

const FURNITURE: Record<string, FurnitureSpec[]> = {
  bedroom: [
    { kind: 'bed', color: '#b8c7ff', wFt: 5, dFt: 7, hFt: 2, anchor: 'back' },
  ],
  master_bedroom: [
    { kind: 'bed', color: '#9fb4ff', wFt: 6.5, dFt: 7, hFt: 2, anchor: 'back' },
  ],
  drawing_room: [
    { kind: 'sofa', color: '#f09999', wFt: 7, dFt: 3, hFt: 2.5, anchor: 'back' },
  ],
  tv_lounge: [
    { kind: 'sofa', color: '#f4a4a4', wFt: 6, dFt: 3, hFt: 2.5, anchor: 'back' },
  ],
  dining: [
    { kind: 'table', color: '#c8a070', wFt: 5, dFt: 3, hFt: 2.5, anchor: 'centre' },
  ],
  kitchen: [
    { kind: 'counter', color: '#d0a070', wFt: 1.8, dFt: 7, hFt: 3, anchor: 'left' },
  ],
  bathroom: [
    { kind: 'wc', color: '#e8e8ea', wFt: 1.5, dFt: 2, hFt: 2.5, anchor: 'back' },
  ],
  attached_bath: [
    { kind: 'wc', color: '#e8e8ea', wFt: 1.5, dFt: 2, hFt: 2.5, anchor: 'back' },
  ],
  car_porch: [
    { kind: 'car', color: '#333a4a', wFt: 6, dFt: 14, hFt: 5, anchor: 'centre' },
  ],
};

function furnitureFor(
  rect: { x: number; y: number; w: number; h: number },
  roomId: string,
  type: string,
): FurnitureBox[] {
  const specs = FURNITURE[type];
  if (!specs) return [];
  const out: FurnitureBox[] = [];
  for (const s of specs) {
    const wFt = Math.min(s.wFt, rect.w - 1.5);
    const dFt = Math.min(s.dFt, rect.h - 1.5);
    if (wFt <= 0 || dFt <= 0) continue;
    let cx = rect.x + rect.w / 2;
    let cy = rect.y + rect.h / 2;
    switch (s.anchor) {
      case 'back': cy = rect.y + rect.h - dFt / 2 - 0.5; break;
      case 'front': cy = rect.y + dFt / 2 + 0.5; break;
      case 'left': cx = rect.x + wFt / 2 + 0.5; break;
      case 'right': cx = rect.x + rect.w - wFt / 2 - 0.5; break;
      default: break;
    }
    out.push({
      cx, cy,
      cz: s.hFt / 2,
      sx: wFt, sz: dFt, sy: s.hFt,
      color: s.color,
      roomId,
      kind: s.kind,
    });
  }
  return out;
}

// ---------- Build ----------

export function buildScene(
  plan: Plan,
  wallHeightFt: number = DEFAULT_WALL_HEIGHT_FT,
): SceneData {
  const plot = plan.plot;
  const slabs: SlabBox[] = [];
  const walls: WallBox[] = [];
  const furniture: FurnitureBox[] = [];

  for (const room of planRooms(plan)) {
    const rect = roomBounds(room.polygon.outer);
    const col = roomColor(room.type);
    slabs.push({
      cx: rect.x + rect.w / 2,
      cy: rect.y + rect.h / 2,
      sx: rect.w,
      sz: rect.h,
      color: col.fill,
      roomId: room.id,
      name: room.name,
      type: room.type,
    });

    furniture.push(...furnitureFor(rect, room.id, room.type));

    const edges = roomEdges(rect, plot);
    for (const e of edges) {
      const ops = openingsOnEdge(e, plan);
      const segs = carveEdge(e, ops, wallHeightFt);
      for (const s of segs) {
        if (s.topFt - s.bottomFt < 1e-3) continue;
        const sLen = s.aEnd - s.aStart;
        if (sLen < 1e-3) continue;
        const cxAlong = (s.aStart + s.aEnd) / 2;
        if (e.axis === 'x') {
          walls.push({
            cx: cxAlong,
            cy: (s.bottomFt + s.topFt) / 2,
            cz: e.pos,
            sx: sLen,
            sy: s.topFt - s.bottomFt,
            sz: WALL_THICKNESS_FT,
            roomId: room.id,
            exterior: e.exterior,
          });
        } else {
          walls.push({
            cx: e.pos,
            cy: (s.bottomFt + s.topFt) / 2,
            cz: cxAlong,
            sx: WALL_THICKNESS_FT,
            sy: s.topFt - s.bottomFt,
            sz: sLen,
            roomId: room.id,
            exterior: e.exterior,
          });
        }
      }
    }
  }

  return {
    slabs,
    walls,
    furniture,
    plotWidthFt: plot.width_ft,
    plotDepthFt: plot.depth_ft,
  };
}

export type { Opening };
