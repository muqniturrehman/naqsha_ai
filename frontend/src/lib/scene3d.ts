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
  shape?: 'box' | 'cyl' | 'sphere';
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
//
// Approximate, axis-aligned blocks placed by anchor rules (visual aid, not
// interior design). `ox`/`oz` shift a piece from its anchor (ft, +x right,
// +z towards the rear), `y0` lifts it off the floor, `shape` picks the mesh.
// A piece that would poke outside its room is skipped.

type Anchor =
  | 'centre' | 'front' | 'back' | 'left' | 'right'
  | 'front-left' | 'front-right' | 'back-left' | 'back-right';

interface FurnitureSpec {
  kind: string;
  color: string;
  wFt: number;                // width along room x
  dFt: number;                // depth along room z
  hFt: number;                // height
  anchor?: Anchor;
  ox?: number;
  oz?: number;
  y0?: number;
  shape?: 'box' | 'cyl' | 'sphere';
}

const WOOD = '#8b5e3c';
const FABRIC = '#c9b8a6';
const LINEN = '#f4efe6';

function bedSet(bedW: number, quilt: string): FurnitureSpec[] {
  return [
    { kind: 'bed', color: WOOD, wFt: bedW, dFt: 6.5, hFt: 1.4, anchor: 'back' },
    { kind: 'mattress', color: LINEN, wFt: bedW - 0.2, dFt: 6.3, hFt: 0.5, anchor: 'back', oz: -0.1, y0: 1.4 },
    { kind: 'quilt', color: quilt, wFt: bedW, dFt: 3.8, hFt: 0.12, anchor: 'back', oz: -2.6, y0: 1.85 },
    { kind: 'headboard', color: WOOD, wFt: bedW + 0.4, dFt: 0.35, hFt: 3.6, anchor: 'back' },
    { kind: 'pillow', color: '#ffffff', wFt: bedW / 2 - 0.4, dFt: 1.2, hFt: 0.4, anchor: 'back', ox: -bedW / 4, oz: -0.5, y0: 1.9 },
    { kind: 'pillow', color: '#ffffff', wFt: bedW / 2 - 0.4, dFt: 1.2, hFt: 0.4, anchor: 'back', ox: bedW / 4, oz: -0.5, y0: 1.9 },
    { kind: 'side_table', color: WOOD, wFt: 1.4, dFt: 1.4, hFt: 2, anchor: 'back', ox: -(bedW / 2 + 1.1) },
    { kind: 'side_table', color: WOOD, wFt: 1.4, dFt: 1.4, hFt: 2, anchor: 'back', ox: bedW / 2 + 1.1 },
    { kind: 'wardrobe', color: '#a47551', wFt: 4, dFt: 2, hFt: 7, anchor: 'front-right' },
  ];
}

function sofaSet(color: string): FurnitureSpec[] {
  return [
    { kind: 'sofa', color, wFt: 7, dFt: 3, hFt: 1.4, anchor: 'back' },
    { kind: 'sofa_back', color, wFt: 7, dFt: 0.8, hFt: 2.8, anchor: 'back' },
    { kind: 'armchair', color, wFt: 2.8, dFt: 2.8, hFt: 1.4, anchor: 'left', oz: 0.5 },
    { kind: 'armchair', color, wFt: 2.8, dFt: 2.8, hFt: 1.4, anchor: 'right', oz: 0.5 },
    { kind: 'rug', color: '#b45309', wFt: 7, dFt: 5, hFt: 0.03, anchor: 'centre' },
    { kind: 'coffee_table', color: WOOD, wFt: 3.5, dFt: 2, hFt: 1.3, anchor: 'centre' },
  ];
}

const FURNITURE: Record<string, FurnitureSpec[]> = {
  bedroom: bedSet(4.5, '#7c9cbf'),
  master_bedroom: bedSet(6, '#9b4d5e'),
  servant_quarter: [
    { kind: 'bed', color: WOOD, wFt: 3.5, dFt: 6.5, hFt: 1.6, anchor: 'back-left' },
    { kind: 'mattress', color: LINEN, wFt: 3.3, dFt: 6.3, hFt: 0.4, anchor: 'back-left', y0: 1.6 },
  ],
  drawing_room: sofaSet('#7f1d1d'),
  tv_lounge: [
    ...sofaSet('#475569').filter((f) => f.kind !== 'armchair'),
    { kind: 'tv_unit', color: '#3f3f46', wFt: 6, dFt: 1.4, hFt: 1.8, anchor: 'front' },
    { kind: 'tv', color: '#0a0a0a', wFt: 4.6, dFt: 0.2, hFt: 2.6, anchor: 'front', oz: 0.3, y0: 2.2 },
  ],
  dining: [
    { kind: 'table_top', color: WOOD, wFt: 5.5, dFt: 3, hFt: 0.15, anchor: 'centre', y0: 2.35 },
    { kind: 'table_base', color: '#5b3a24', wFt: 4, dFt: 1, hFt: 2.35, anchor: 'centre' },
    ...[-1.8, 0, 1.8].flatMap((ox) => [
      { kind: 'chair', color: FABRIC, wFt: 1.4, dFt: 1.4, hFt: 1.5, anchor: 'centre' as Anchor, ox, oz: 2.2 },
      { kind: 'chair', color: FABRIC, wFt: 1.4, dFt: 1.4, hFt: 1.5, anchor: 'centre' as Anchor, ox, oz: -2.2 },
    ]),
  ],
  kitchen: [
    { kind: 'counter', color: '#e7e5e4', wFt: 2, dFt: 8, hFt: 2.9, anchor: 'left' },
    { kind: 'counter', color: '#e7e5e4', wFt: 6, dFt: 2, hFt: 2.9, anchor: 'back' },
    { kind: 'stove', color: '#1f2937', wFt: 1.8, dFt: 2, hFt: 0.15, anchor: 'back', y0: 2.9 },
    { kind: 'fridge', color: '#d4d4d8', wFt: 2.4, dFt: 2.3, hFt: 6, anchor: 'front-right' },
  ],
  bathroom: [
    { kind: 'wc', color: '#fafafa', wFt: 1.5, dFt: 2.2, hFt: 1.4, anchor: 'back-left' },
    { kind: 'basin', color: '#fafafa', wFt: 1.8, dFt: 1.4, hFt: 2.8, anchor: 'back-right' },
    { kind: 'shower', color: '#cbd5e1', wFt: 3, dFt: 3, hFt: 0.15, anchor: 'front-left' },
  ],
  attached_bath: [
    { kind: 'wc', color: '#fafafa', wFt: 1.5, dFt: 2.2, hFt: 1.4, anchor: 'back-left' },
    { kind: 'basin', color: '#fafafa', wFt: 1.8, dFt: 1.4, hFt: 2.8, anchor: 'back-right' },
    { kind: 'shower', color: '#cbd5e1', wFt: 3, dFt: 3, hFt: 0.15, anchor: 'front-left' },
  ],
  car_porch: [
    { kind: 'car', color: '#1e3a5f', wFt: 5.8, dFt: 13, hFt: 2.2, anchor: 'centre', y0: 0.7 },
    { kind: 'car_cabin', color: '#93c5fd', wFt: 5.2, dFt: 6.5, hFt: 1.7, anchor: 'centre', oz: 0.6, y0: 2.9 },
    ...[-2.6, 2.6].flatMap((ox) =>
      [-4.2, 4.2].map((oz) => ({
        kind: 'wheel', color: '#111827', wFt: 0.7, dFt: 2.1, hFt: 2.1, anchor: 'centre' as Anchor, ox, oz,
      })),
    ),
  ],
  lawn: [
    { kind: 'tree_trunk', color: '#6b4423', wFt: 0.7, dFt: 0.7, hFt: 5, anchor: 'back-left', shape: 'cyl' },
    { kind: 'tree_crown', color: '#2f7d32', wFt: 5, dFt: 5, hFt: 5, anchor: 'back-left', y0: 5, shape: 'sphere' },
    { kind: 'shrub', color: '#3f9142', wFt: 2.2, dFt: 2.2, hFt: 2.2, anchor: 'front-right', shape: 'sphere' },
  ],
  open_courtyard: [
    { kind: 'charpai', color: '#c8a06a', wFt: 3.2, dFt: 6.2, hFt: 1.5, anchor: 'centre' },
    { kind: 'planter', color: '#b45309', wFt: 1.6, dFt: 1.6, hFt: 1.4, anchor: 'back-left', shape: 'cyl' },
    { kind: 'plant', color: '#2f7d32', wFt: 2, dFt: 2, hFt: 2, anchor: 'back-left', y0: 1.3, shape: 'sphere' },
    { kind: 'planter', color: '#b45309', wFt: 1.6, dFt: 1.6, hFt: 1.4, anchor: 'front-right', shape: 'cyl' },
    { kind: 'plant', color: '#2f7d32', wFt: 2, dFt: 2, hFt: 2, anchor: 'front-right', y0: 1.3, shape: 'sphere' },
  ],
  store: [
    { kind: 'shelf', color: '#a8a29e', wFt: 1.5, dFt: 4.5, hFt: 6.5, anchor: 'left' },
  ],
  prayer_room: [
    { kind: 'prayer_mat', color: '#166534', wFt: 2.4, dFt: 4, hFt: 0.04, anchor: 'centre' },
    { kind: 'bookshelf', color: WOOD, wFt: 3, dFt: 1, hFt: 4, anchor: 'back' },
  ],
  lobby: [
    { kind: 'console', color: WOOD, wFt: 1.2, dFt: 3.5, hFt: 2.6, anchor: 'left' },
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
  const M = 0.5;   // gap to walls
  for (const s of specs) {
    const wFt = s.wFt;
    const dFt = s.dFt;
    if (wFt > rect.w - 2 * M + 1e-6 || dFt > rect.h - 2 * M + 1e-6) continue;
    let cx = rect.x + rect.w / 2;
    let cy = rect.y + rect.h / 2;
    const a = s.anchor ?? 'centre';
    if (a.includes('back')) cy = rect.y + rect.h - dFt / 2 - M;
    if (a.includes('front')) cy = rect.y + dFt / 2 + M;
    if (a.includes('left')) cx = rect.x + wFt / 2 + M;
    if (a.includes('right')) cx = rect.x + rect.w - wFt / 2 - M;
    cx += s.ox ?? 0;
    cy += s.oz ?? 0;
    // Skip pieces that would poke out of the room.
    if (cx - wFt / 2 < rect.x + 0.2 || cx + wFt / 2 > rect.x + rect.w - 0.2) continue;
    if (cy - dFt / 2 < rect.y + 0.2 || cy + dFt / 2 > rect.y + rect.h - 0.2) continue;
    out.push({
      cx, cy,
      cz: (s.y0 ?? 0) + s.hFt / 2,
      sx: wFt, sz: dFt, sy: s.hFt,
      color: s.color,
      roomId,
      kind: s.kind,
      shape: s.shape ?? 'box',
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
