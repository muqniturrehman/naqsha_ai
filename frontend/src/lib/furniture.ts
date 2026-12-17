// Furniture: one data model (plan.furniture) for the 2D plan, the 3D view
// and the PDF. Each item is an axis-aligned footprint rectangle plus a
// rotation (0/90/180/270). In the item's own frame, width runs along x,
// depth along y, and the "back" of the piece (headboard, sofa back, the
// counter's wall side) sits at the far end of y. Rotation turns the piece
// clockwise on the plan.
//
// Furniture is a visual aid only: no compliance check reads it.
import type { Furniture1, Plan, RoomType } from '@/types/plan';
import { roomBounds, type Rect } from './geometry';

export type FurnitureKind =
  | 'double_bed' | 'single_bed' | 'wardrobe' | 'side_table' | 'dressing_table' | 'desk'
  | 'sofa_3' | 'sofa_2' | 'armchair' | 'coffee_table' | 'tv_unit' | 'rug'
  | 'dining_table' | 'counter' | 'stove' | 'sink' | 'fridge'
  | 'wc' | 'basin' | 'shower'
  | 'car' | 'plant' | 'prayer_mat' | 'shelf' | 'charpai' | 'washing_machine'
  | 'stair_flight';

export interface CatalogueItem {
  kind: FurnitureKind;
  label: string;
  w: number; // ft, along x at rotation 0
  d: number; // ft, along y at rotation 0
  group: 'Bedroom' | 'Living' | 'Dining & kitchen' | 'Bath' | 'Outdoor & other';
}

export const CATALOGUE: CatalogueItem[] = [
  { kind: 'double_bed', label: 'Double bed', w: 6, d: 6.75, group: 'Bedroom' },
  { kind: 'single_bed', label: 'Single bed', w: 3.5, d: 6.5, group: 'Bedroom' },
  { kind: 'wardrobe', label: 'Wardrobe', w: 4, d: 2, group: 'Bedroom' },
  { kind: 'side_table', label: 'Side table', w: 1.5, d: 1.5, group: 'Bedroom' },
  { kind: 'dressing_table', label: 'Dressing table', w: 3.5, d: 1.5, group: 'Bedroom' },
  { kind: 'desk', label: 'Study desk', w: 4, d: 2, group: 'Bedroom' },
  { kind: 'sofa_3', label: '3-seat sofa', w: 7, d: 3, group: 'Living' },
  { kind: 'sofa_2', label: '2-seat sofa', w: 5, d: 3, group: 'Living' },
  { kind: 'armchair', label: 'Armchair', w: 2.8, d: 2.8, group: 'Living' },
  { kind: 'coffee_table', label: 'Coffee table', w: 3.5, d: 2, group: 'Living' },
  { kind: 'tv_unit', label: 'TV unit', w: 6, d: 1.5, group: 'Living' },
  { kind: 'rug', label: 'Rug', w: 7, d: 5, group: 'Living' },
  { kind: 'dining_table', label: 'Dining table (6)', w: 6, d: 6, group: 'Dining & kitchen' },
  { kind: 'counter', label: 'Kitchen counter', w: 7, d: 2, group: 'Dining & kitchen' },
  { kind: 'stove', label: 'Stove', w: 2.5, d: 2, group: 'Dining & kitchen' },
  { kind: 'sink', label: 'Sink', w: 2.5, d: 2, group: 'Dining & kitchen' },
  { kind: 'fridge', label: 'Fridge', w: 2.5, d: 2.3, group: 'Dining & kitchen' },
  { kind: 'wc', label: 'WC', w: 1.6, d: 2.3, group: 'Bath' },
  { kind: 'basin', label: 'Basin', w: 1.8, d: 1.4, group: 'Bath' },
  { kind: 'shower', label: 'Shower', w: 3, d: 3, group: 'Bath' },
  { kind: 'washing_machine', label: 'Washing machine', w: 2.2, d: 2.2, group: 'Bath' },
  { kind: 'car', label: 'Car', w: 6, d: 14, group: 'Outdoor & other' },
  { kind: 'plant', label: 'Plant', w: 2, d: 2, group: 'Outdoor & other' },
  { kind: 'charpai', label: 'Charpai', w: 3.2, d: 6.2, group: 'Outdoor & other' },
  { kind: 'prayer_mat', label: 'Prayer mat', w: 2.5, d: 4.2, group: 'Outdoor & other' },
  { kind: 'shelf', label: 'Shelf', w: 4.5, d: 1.5, group: 'Outdoor & other' },
];

const BY_KIND: Record<string, CatalogueItem> = Object.fromEntries(
  CATALOGUE.map((c) => [c.kind, c]),
);

export function catalogueItem(kind: string): CatalogueItem | undefined {
  return BY_KIND[kind];
}

export function furnitureLabel(kind: string): string {
  if (kind === 'stair_flight') return 'Stair';
  return BY_KIND[kind]?.label ?? kind.replace(/_/g, ' ');
}

// ---------- Geometry ----------

export function itemRect(f: Furniture1): Rect {
  return roomBounds(f.polygon.outer);
}

function rectOuter(r: Rect) {
  return [
    { x: r.x, y: r.y },
    { x: r.x + r.w, y: r.y },
    { x: r.x + r.w, y: r.y + r.h },
    { x: r.x, y: r.y + r.h },
  ] as Furniture1['polygon']['outer'];
}

export function rot(f: Furniture1): number {
  return (((f.rotation_deg ?? 0) % 360) + 360) % 360;
}

function uid(): string {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export function makeItem(
  roomId: string,
  kind: FurnitureKind,
  cx: number,
  cy: number,
  rotation = 0,
  size?: { w: number; d: number },
): Furniture1 {
  const c = BY_KIND[kind];
  const w0 = size?.w ?? c?.w ?? 2;
  const d0 = size?.d ?? c?.d ?? 2;
  const turned = rotation % 180 !== 0;
  const w = turned ? d0 : w0;
  const h = turned ? w0 : d0;
  return {
    id: uid(),
    room_id: roomId,
    kind,
    rotation_deg: rotation,
    polygon: { outer: rectOuter({ x: cx - w / 2, y: cy - h / 2, w, h }), holes: [] },
  };
}

/** Keep an item fully inside `r` by sliding it (no resize). */
export function clampInto(f: Furniture1, r: Rect, margin = 0.15): Furniture1 {
  const it = itemRect(f);
  const x = Math.min(Math.max(it.x, r.x + margin), r.x + r.w - it.w - margin);
  const y = Math.min(Math.max(it.y, r.y + margin), r.y + r.h - it.h - margin);
  if (x === it.x && y === it.y) return f;
  return { ...f, polygon: { ...f.polygon, outer: rectOuter({ x, y, w: it.w, h: it.h }) } };
}

export function moveItem(f: Furniture1, dx: number, dy: number): Furniture1 {
  const it = itemRect(f);
  return {
    ...f,
    polygon: { ...f.polygon, outer: rectOuter({ x: it.x + dx, y: it.y + dy, w: it.w, h: it.h }) },
  };
}

export function placeItemAt(f: Furniture1, x: number, y: number): Furniture1 {
  const it = itemRect(f);
  return { ...f, polygon: { ...f.polygon, outer: rectOuter({ x, y, w: it.w, h: it.h }) } };
}

/** Rotate 90° clockwise about the item's centre. */
export function rotateItem(f: Furniture1): Furniture1 {
  const it = itemRect(f);
  const cx = it.x + it.w / 2;
  const cy = it.y + it.h / 2;
  return {
    ...f,
    rotation_deg: (rot(f) + 90) % 360,
    polygon: {
      ...f.polygon,
      outer: rectOuter({ x: cx - it.h / 2, y: cy - it.w / 2, w: it.h, h: it.w }),
    },
  };
}

// ---------- Auto-furnishing ----------
//
// Presets per room type. Anchors place a piece against a wall of the room
// (back = rear wall, front = road-side wall). A piece that does not fit is
// skipped, so small rooms simply get fewer pieces.

type Anchor =
  | 'centre' | 'front' | 'back' | 'left' | 'right'
  | 'front-left' | 'front-right' | 'back-left' | 'back-right';

interface Preset {
  kind: FurnitureKind;
  anchor: Anchor;
  rotation?: number;
  ox?: number;
  oy?: number;
  w?: number;
  d?: number;
}

const M = 0.4; // gap to the wall

function bedroomPreset(bed: FurnitureKind): Preset[] {
  const bw = bed === 'double_bed' ? 6 : 4.5;
  return [
    { kind: bed, anchor: 'back', w: bw },
    { kind: 'side_table', anchor: 'back', ox: -(bw / 2 + 1.1) },
    { kind: 'side_table', anchor: 'back', ox: bw / 2 + 1.1 },
    { kind: 'wardrobe', anchor: 'front-right', rotation: 180 },
  ];
}

const PRESETS: Partial<Record<RoomType, Preset[]>> = {
  master_bedroom: bedroomPreset('double_bed'),
  bedroom: bedroomPreset('double_bed'),
  servant_quarter: [
    { kind: 'single_bed', anchor: 'back-left' },
    { kind: 'shelf', anchor: 'front-right', rotation: 180 },
  ],
  drawing_room: [
    { kind: 'rug', anchor: 'centre', w: 6, d: 4.5 },
    { kind: 'sofa_3', anchor: 'back' },
    { kind: 'armchair', anchor: 'left', rotation: 90 },
    { kind: 'armchair', anchor: 'right', rotation: 270 },
    { kind: 'coffee_table', anchor: 'centre' },
  ],
  tv_lounge: [
    { kind: 'rug', anchor: 'centre', w: 6, d: 4.5 },
    { kind: 'sofa_3', anchor: 'back' },
    { kind: 'coffee_table', anchor: 'centre' },
    { kind: 'tv_unit', anchor: 'front', rotation: 180 },
  ],
  dining: [{ kind: 'dining_table', anchor: 'centre' }],
  kitchen: [
    { kind: 'counter', anchor: 'back', w: 6 },
    { kind: 'counter', anchor: 'left', rotation: 90, w: 5 },
    { kind: 'fridge', anchor: 'front-right', rotation: 180 },
  ],
  bathroom: [
    { kind: 'wc', anchor: 'back-left' },
    { kind: 'basin', anchor: 'back-right' },
    { kind: 'shower', anchor: 'front-left', w: 2.8, d: 2.8 },
  ],
  attached_bath: [
    { kind: 'wc', anchor: 'back-left' },
    { kind: 'basin', anchor: 'back-right' },
    { kind: 'shower', anchor: 'front-left', w: 2.8, d: 2.8 },
  ],
  car_porch: [{ kind: 'car', anchor: 'centre' }],
  open_courtyard: [
    { kind: 'charpai', anchor: 'centre' },
    { kind: 'plant', anchor: 'back-left' },
    { kind: 'plant', anchor: 'front-right' },
  ],
  lawn: [{ kind: 'plant', anchor: 'back-left' }],
  store: [{ kind: 'shelf', anchor: 'left', rotation: 90 }],
  prayer_room: [{ kind: 'prayer_mat', anchor: 'centre' }],
  laundry: [{ kind: 'washing_machine', anchor: 'back-left' }],
};

function placePreset(p: Preset, r: Rect, roomId: string): Furniture1 | null {
  const c = BY_KIND[p.kind];
  if (!c) return null;
  const rotation = p.rotation ?? 0;
  const w0 = p.w ?? c.w;
  const d0 = p.d ?? c.d;
  const turned = rotation % 180 !== 0;
  const w = turned ? d0 : w0;
  const h = turned ? w0 : d0;
  if (w > r.w - 2 * M + 1e-6 || h > r.h - 2 * M + 1e-6) return null;
  let cx = r.x + r.w / 2;
  let cy = r.y + r.h / 2;
  if (p.anchor.includes('back')) cy = r.y + r.h - h / 2 - M;
  if (p.anchor.includes('front')) cy = r.y + h / 2 + M;
  if (p.anchor.includes('left')) cx = r.x + w / 2 + M;
  if (p.anchor.includes('right')) cx = r.x + r.w - w / 2 - M;
  cx += p.ox ?? 0;
  cy += p.oy ?? 0;
  if (cx - w / 2 < r.x + 0.1 || cx + w / 2 > r.x + r.w - 0.1) return null;
  if (cy - h / 2 < r.y + 0.1 || cy + h / 2 > r.y + r.h - 0.1) return null;
  return makeItem(roomId, p.kind, cx, cy, rotation, { w: w0, d: d0 });
}

function overlaps(a: Rect, b: Rect) {
  return a.x < b.x + b.w - 0.05 && b.x < a.x + a.w - 0.05 && a.y < b.y + b.h - 0.05 && b.y < a.y + a.h - 0.05;
}

/** Default furniture for one room. Pieces that collide with earlier ones
 *  (other than rugs, which sit under things) are dropped. */
export function furnishRoom(roomId: string, type: RoomType, r: Rect): Furniture1[] {
  const out: Furniture1[] = [];
  for (const p of PRESETS[type] ?? []) {
    const item = placePreset(p, r, roomId);
    if (!item) continue;
    const ir = itemRect(item);
    const soft = (k: string) => k === 'rug' || k === 'coffee_table';
    const clash = out.some((o) => !soft(o.kind) && !soft(item.kind) && overlaps(itemRect(o), ir));
    if (clash) continue;
    out.push(item);
  }
  return out;
}

/** Fill plan.furniture for every room when the plan has none yet. */
export function ensureFurnished(plan: Plan): Plan {
  if ((plan.furniture ?? []).length > 0) return plan;
  const items: Furniture1[] = [];
  for (const f of plan.floors) {
    for (const room of f.rooms ?? []) {
      items.push(...furnishRoom(room.id, room.type, roomBounds(room.polygon.outer)));
    }
  }
  return { ...plan, furniture: items };
}

/** Replace a room's furniture with fresh defaults (after a swap or retype). */
export function refurnishRoom(plan: Plan, roomId: string): Plan {
  const room = plan.floors.flatMap((f) => f.rooms ?? []).find((r) => r.id === roomId);
  const kept = (plan.furniture ?? []).filter((f) => f.room_id !== roomId);
  if (!room) return { ...plan, furniture: kept };
  return {
    ...plan,
    furniture: [...kept, ...furnishRoom(room.id, room.type, roomBounds(room.polygon.outer))],
  };
}

/** Which room's rectangle contains a point (first match). */
export function roomAt(plan: Plan, x: number, y: number): string | null {
  for (const f of plan.floors) {
    for (const r of f.rooms ?? []) {
      const b = roomBounds(r.polygon.outer);
      if (x >= b.x && x <= b.x + b.w && y >= b.y && y <= b.y + b.h) return r.id;
    }
  }
  return null;
}

// ---------- 3D pieces ----------
//
// Each kind becomes a few coloured blocks in the item's own frame
// (lx across, ly along depth with the back at +d/2, y0 above the floor).

export interface Piece3D {
  lx: number;
  ly: number;
  w: number;
  d: number;
  h: number;
  y0: number;
  color: string;
  shape?: 'box' | 'cyl' | 'sphere';
}

const WOOD = '#8b5e3c';
const LINEN = '#f4efe6';
const FABRIC = '#c9b8a6';

export function pieces3D(kind: string, w: number, d: number): Piece3D[] {
  const B = (lx: number, ly: number, pw: number, pd: number, h: number, y0: number, color: string, shape?: Piece3D['shape']): Piece3D =>
    ({ lx, ly, w: pw, d: pd, h, y0, color, shape });
  switch (kind) {
    case 'double_bed':
    case 'single_bed': {
      const quilt = kind === 'double_bed' ? '#9b4d5e' : '#7c9cbf';
      const out = [
        B(0, 0, w, d, 1.3, 0, WOOD),
        B(0, 0, w - 0.2, d - 0.2, 0.5, 1.3, LINEN),
        B(0, -d / 2 + 1.9, w, 3.6, 0.12, 1.8, quilt),
        B(0, d / 2 - 0.15, w + 0.2, 0.3, 3.5, 0, WOOD),
      ];
      if (kind === 'double_bed') {
        out.push(B(-w / 4, d / 2 - 1, w / 2 - 0.5, 1.1, 0.4, 1.8, '#ffffff'));
        out.push(B(w / 4, d / 2 - 1, w / 2 - 0.5, 1.1, 0.4, 1.8, '#ffffff'));
      } else out.push(B(0, d / 2 - 1, w - 0.8, 1.1, 0.4, 1.8, '#ffffff'));
      return out;
    }
    case 'wardrobe': return [B(0, 0, w, d, 7, 0, '#a47551')];
    case 'side_table': return [B(0, 0, w, d, 2, 0, WOOD)];
    case 'dressing_table': return [B(0, 0, w, d, 2.6, 0, WOOD), B(0, d / 2 - 0.1, w * 0.7, 0.15, 2.5, 2.6, '#cbd5e1')];
    case 'desk': return [B(0, 0, w, d, 2.5, 0, WOOD)];
    case 'sofa_3':
    case 'sofa_2':
    case 'armchair': {
      const c = kind === 'armchair' ? '#7f1d1d' : '#475569';
      return [B(0, -0.3, w, d - 0.6, 1.4, 0, c), B(0, d / 2 - 0.4, w, 0.8, 2.8, 0, c)];
    }
    case 'coffee_table': return [B(0, 0, w, d, 1.3, 0, WOOD)];
    case 'tv_unit': return [B(0, 0, w, d, 1.8, 0, '#3f3f46'), B(0, d / 2 - 0.3, w * 0.8, 0.2, 2.6, 2.2, '#0a0a0a')];
    case 'rug': return [B(0, 0, w, d, 0.03, 0, '#b45309')];
    case 'dining_table': {
      const out = [B(0, 0, w - 1.6, d - 3, 0.15, 2.35, WOOD), B(0, 0, w - 3, 1, 2.35, 0, '#5b3a24')];
      for (const ox of [-(w - 2.6) / 2, 0, (w - 2.6) / 2]) {
        out.push(B(ox, d / 2 - 0.8, 1.4, 1.4, 1.5, 0, FABRIC));
        out.push(B(ox, -d / 2 + 0.8, 1.4, 1.4, 1.5, 0, FABRIC));
      }
      return out;
    }
    case 'counter': return [B(0, 0, w, d, 2.9, 0, '#e7e5e4'), B(-w / 4, 0, Math.min(2, w / 3), d - 0.4, 0.1, 2.9, '#1f2937')];
    case 'stove': return [B(0, 0, w, d, 2.9, 0, '#e7e5e4'), B(0, 0, w - 0.4, d - 0.4, 0.1, 2.9, '#1f2937')];
    case 'sink': return [B(0, 0, w, d, 2.9, 0, '#e7e5e4'), B(0, 0, w - 0.8, d - 0.6, 0.1, 2.85, '#94a3b8')];
    case 'fridge': return [B(0, 0, w, d, 6, 0, '#d4d4d8')];
    case 'wc': return [B(0, d / 2 - 0.4, w, 0.8, 2.6, 0, '#fafafa'), B(0, -0.3, w - 0.2, d - 0.8, 1.3, 0, '#fafafa')];
    case 'basin': return [B(0, 0, w, d, 2.8, 0, '#fafafa')];
    case 'shower': return [B(0, 0, w, d, 0.15, 0, '#cbd5e1')];
    case 'washing_machine': return [B(0, 0, w, d, 2.8, 0, '#f1f5f9')];
    case 'car': {
      const out = [B(0, 0, w - 0.2, d, 2.2, 0.7, '#1e3a5f'), B(0, -0.6, w - 0.8, d * 0.45, 1.7, 2.9, '#93c5fd')];
      for (const ox of [-(w / 2 - 0.5), w / 2 - 0.5]) {
        for (const oy of [-d * 0.32, d * 0.32]) out.push(B(ox, oy, 0.7, 2.1, 2.1, 0, '#111827'));
      }
      return out;
    }
    case 'plant': return [B(0, 0, w * 0.7, d * 0.7, 1.4, 0, '#b45309', 'cyl'), B(0, 0, w, d, w, 1.3, '#2f7d32', 'sphere')];
    case 'charpai': return [B(0, 0, w, d, 1.5, 0, '#c8a06a')];
    case 'prayer_mat': return [B(0, 0, w, d, 0.04, 0, '#166534')];
    case 'shelf': return [B(0, 0, w, d, 6.5, 0, '#a8a29e')];
    default: return [B(0, 0, w, d, 2, 0, '#9ca3af')];
  }
}

/** World-space boxes for one furniture item: cx, cy (plan ft), sizes, lift. */
export function worldPieces(f: Furniture1): Array<{
  cx: number; cy: number; sx: number; sz: number; sy: number; y0: number; color: string; shape: 'box' | 'cyl' | 'sphere';
}> {
  const r = itemRect(f);
  const turned = rot(f) % 180 !== 0;
  const w = turned ? r.h : r.w;
  const d = turned ? r.w : r.h;
  const cx = r.x + r.w / 2;
  const cy = r.y + r.h / 2;
  const a = rot(f);
  return pieces3D(f.kind, w, d).map((p) => {
    // Local (lx, ly) → plan, rotating clockwise by a (y grows to the rear).
    let x = p.lx;
    let y = p.ly;
    let sx = p.w;
    let sz = p.d;
    if (a === 90) { x = -p.ly; y = p.lx; sx = p.d; sz = p.w; }
    else if (a === 180) { x = -p.lx; y = -p.ly; }
    else if (a === 270) { x = p.ly; y = -p.lx; sx = p.d; sz = p.w; }
    return { cx: cx + x, cy: cy + y, sx, sz, sy: p.h, y0: p.y0, color: p.color, shape: p.shape ?? 'box' };
  });
}
