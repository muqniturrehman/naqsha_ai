import { describe, expect, it } from 'vitest';
import type { Plan } from '@/types/plan';
import { buildScene, DEFAULT_WALL_HEIGHT_FT, WALL_THICKNESS_FT } from './scene3d';

// Minimal plan with one room + one door on its south wall. We skip the
// heavy Pydantic shape — buildScene only reads fields it needs.
function onePlan(): Plan {
  const room = {
    id: 'r1',
    type: 'bedroom',
    name: 'Bedroom',
    polygon: {
      outer: [
        { x: 2, y: 5 },
        { x: 12, y: 5 },
        { x: 12, y: 15 },
        { x: 2, y: 15 },
      ],
      holes: [],
    },
  };
  const wallSouth = {
    id: 'w1', a: { x: 2, y: 5 }, b: { x: 12, y: 5 },
    exterior: false, thickness_ft: 0.75, room_ids: ['r1'],
  };
  return {
    meta: {
      plan_id: '00000000-0000-0000-0000-000000000000',
      version: 1, created_by: 'test', created_at: '2026-12-17T00:00:00Z',
      brief: {
        raw_text: 't', bedrooms: 1, bathrooms: 1, attached_baths: 0,
        needs_drawing_room: false, needs_tv_lounge: false,
        needs_dining: false, needs_car_porch: false,
        needs_servant_quarter: false, needs_store: false,
        needs_lawn: false, needs_sehan: false, needs_prayer_room: false,
        kitchen_type: 'closed', floors: 1, extras: {},
      },
      note: 'Pre-design aid',
    },
    plot: { width_ft: 25, depth_ft: 45, facing: 'S', road_sides: ['front'], authority: 'LDA' },
    floors: [{ index: 0, height_ft: 10, rooms: [room], stairs: [] }],
    walls: [wallSouth],
    openings: [
      { id: 'o1', wall_id: 'w1', kind: 'door',
        offset_ft: 3.0, width_ft: 3.0, height_ft: 7, sill_ft: 0, swing: 'left' },
    ],
    furniture: [],
  } as unknown as Plan;
}

describe('buildScene', () => {
  it('produces a slab, four edges, with the south wall carved by the door', () => {
    const scene = buildScene(onePlan(), DEFAULT_WALL_HEIGHT_FT);
    expect(scene.slabs).toHaveLength(1);
    expect(scene.walls.length).toBeGreaterThanOrEqual(4);
    // The south edge runs at z = 5 (the room's y1). Segments on that
    // edge should include a header over the door (3 ft .. 6 ft along x,
    // from DOOR_HEIGHT_FT up to 10), and two solid stubs either side.
    const southSegs = scene.walls.filter(
      (w) => Math.abs(w.cz - 5) < 0.01 && w.sx < 10,
    );
    // Expect: left stub, header, right stub = 3 segments at z=5.
    expect(southSegs.length).toBeGreaterThanOrEqual(3);
    // No segment should cover x in [5,8] at floor level (door gap).
    const floorAt = southSegs.find(
      (w) => w.cy < 3.5 && w.cx > 5 && w.cx < 8,
    );
    expect(floorAt).toBeUndefined();
  });

  it('has thin wall thickness', () => {
    const scene = buildScene(onePlan());
    for (const w of scene.walls) {
      // One of sx or sz matches the thickness; the other is the run.
      const minDim = Math.min(w.sx, w.sz);
      expect(minDim).toBeCloseTo(WALL_THICKNESS_FT, 3);
    }
  });

  it('picks up furniture for the bedroom', () => {
    const scene = buildScene(onePlan());
    expect(scene.furniture.some((f) => f.kind === 'bed')).toBe(true);
  });
});
