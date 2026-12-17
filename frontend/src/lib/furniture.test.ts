import { describe, expect, it } from 'vitest';
import type { Plan } from '@/types/plan';
import { ensureFurnished, itemRect, makeItem, rotateItem, worldPieces } from './furniture';
import { neighbourRects, resizeWithNeighbours, swapRooms, updateRoomRect, getRoomRect } from './edit';

const mk = (id: string, type: string, x0: number, y0: number, x1: number, y1: number) => ({
  id, name: id, type,
  polygon: { outer: [{ x: x0, y: y0 }, { x: x1, y: y0 }, { x: x1, y: y1 }, { x: x0, y: y1 }], holes: [] },
});

function plan(): Plan {
  return {
    meta: { plan_id: 'p', version: 1, created_by: 'user', created_at: '', note: '' },
    plot: { width_ft: 25, depth_ft: 45, facing: 'S', road_sides: ['front'], authority: 'LDA' },
    floors: [{ index: 0, height_ft: 10, rooms: [
      mk('bed', 'bedroom', 0, 29, 10, 41), mk('lounge', 'tv_lounge', 0, 17, 10, 29),
      mk('kit', 'kitchen', 10, 17, 25, 29),
    ], stairs: [] }],
    walls: [], openings: [], furniture: [],
  } as unknown as Plan;
}

describe('furniture', () => {
  it('auto-furnishes rooms and keeps pieces inside them', () => {
    const p = ensureFurnished(plan());
    expect(p.furniture!.length).toBeGreaterThan(4);
    for (const f of p.furniture!) {
      const r = getRoomRect(p, f.room_id)!;
      const it = itemRect(f);
      expect(it.x).toBeGreaterThanOrEqual(r.x);
      expect(it.y + it.h).toBeLessThanOrEqual(r.y + r.h);
    }
  });

  it('rotation swaps the footprint and keeps the centre', () => {
    const f = makeItem('bed', 'single_bed', 5, 35);
    const r0 = itemRect(f);
    const r1 = itemRect(rotateItem(f));
    expect(r1.w).toBeCloseTo(r0.h);
    expect(r1.x + r1.w / 2).toBeCloseTo(5);
    expect(worldPieces(rotateItem(f)).length).toBeGreaterThan(2);
  });

  it('moves furniture with its room', () => {
    const p = ensureFurnished(plan());
    const before = p.furniture!.filter((f) => f.room_id === 'bed').map(itemRect);
    const moved = updateRoomRect(p, 'bed', { x: 0, y: 30, w: 10, h: 12 });
    const after = moved.furniture!.filter((f) => f.room_id === 'bed').map(itemRect);
    expect(after[0].y).toBeCloseTo(before[0].y + 1);
  });
});

describe('wall moves', () => {
  it('moving a shared wall resizes the neighbour too', () => {
    const p = plan();
    const next = { x: 0, y: 17, w: 12, h: 12 }; // lounge grows right by 2
    expect(neighbourRects(p, 'lounge', 'right', next)).toEqual({ kit: { x: 12, y: 17, w: 13, h: 12 } });
    const out = resizeWithNeighbours(p, 'lounge', 'right', next);
    expect(getRoomRect(out, 'kit')).toEqual({ x: 12, y: 17, w: 13, h: 12 });
  });

  it('refuses to crush a neighbour below 3 ft', () => {
    expect(neighbourRects(plan(), 'lounge', 'right', { x: 0, y: 17, w: 23, h: 12 })).toBeNull();
  });

  it('swaps two rooms', () => {
    const out = swapRooms(plan(), 'bed', 'lounge');
    expect(getRoomRect(out, 'bed')).toEqual({ x: 0, y: 17, w: 10, h: 12 });
    expect(getRoomRect(out, 'lounge')).toEqual({ x: 0, y: 29, w: 10, h: 12 });
  });
});
