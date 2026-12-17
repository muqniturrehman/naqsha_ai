import { beforeEach, describe, expect, it } from 'vitest';
import { useStore } from './store';
import type { Plan } from '@/types/plan';
import { addRoom, deleteRoom, renameRoom, updateRoomRect } from '@/lib/edit';

function emptyPlan(): Plan {
  return {
    meta: {
      plan_id: '00000000-0000-0000-0000-000000000000',
      version: 1,
      created_by: 'user',
      created_at: '2026-12-16T00:00:00+00:00',
      brief: {
        raw_text: 'test',
        bedrooms: 2,
        bathrooms: 1,
        attached_baths: 0,
        needs_drawing_room: false,
        needs_tv_lounge: false,
        needs_dining: false,
        needs_car_porch: false,
        needs_servant_quarter: false,
        needs_store: false,
        needs_lawn: false,
        needs_sehan: false,
        needs_prayer_room: false,
        kitchen_type: 'closed',
        floors: 1,
        extras: {},
      },
      note: 'Pre-design aid — not an approved drawing.',
    },
    plot: {
      width_ft: 25,
      depth_ft: 45,
      facing: 'S',
      road_sides: ['front'],
      authority: 'LDA',
    },
    floors: [{ index: 0, height_ft: 10, rooms: [], stairs: [] }],
    walls: [],
    openings: [],
    furniture: [],
  } as unknown as Plan;
}

function initial(plan: Plan | null = null) {
  useStore.setState(useStore.getInitialState());
  if (plan) useStore.setState({ plan });
}

describe('editor store', () => {
  beforeEach(() => {
    useStore.setState(useStore.getInitialState());
  });

  it('commit pushes history and marks dirty', () => {
    const plan = emptyPlan();
    initial(plan);
    const next = addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 }, 'Bed');
    useStore.getState().commit(next);
    const s = useStore.getState();
    expect(s.plan).toBe(next);
    expect(s.editor.past.length).toBe(1);
    expect(s.editor.dirty).toBe(true);
  });

  it('undo restores previous plan', () => {
    const plan = emptyPlan();
    initial(plan);
    const next = addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 });
    useStore.getState().commit(next);
    useStore.getState().undo();
    const s = useStore.getState();
    expect(s.plan).toBe(plan);
    expect(s.editor.future.length).toBe(1);
  });

  it('redo re-applies the undone change', () => {
    const plan = emptyPlan();
    initial(plan);
    const next = addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 });
    useStore.getState().commit(next);
    useStore.getState().undo();
    useStore.getState().redo();
    expect(useStore.getState().plan).toBe(next);
  });

  it('new commit clears redo stack', () => {
    const plan = emptyPlan();
    initial(plan);
    const a = addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 });
    useStore.getState().commit(a);
    useStore.getState().undo();
    const b = addRoom(plan, 'kitchen', { x: 10, y: 0, w: 10, h: 10 });
    useStore.getState().commit(b);
    expect(useStore.getState().editor.future).toEqual([]);
  });

  it('moveRoom via updateRoomRect changes coordinates', () => {
    const plan = emptyPlan();
    const withRoom = addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 });
    initial(withRoom);
    const id = withRoom.floors[0]!.rooms![0]!.id;
    const moved = updateRoomRect(withRoom, id, { x: 5, y: 7, w: 10, h: 10 });
    useStore.getState().commit(moved);
    const out = useStore.getState().plan!.floors[0]!.rooms![0]!.polygon.outer;
    expect(out[0]).toEqual({ x: 5, y: 7 });
    expect(out[2]).toEqual({ x: 15, y: 17 });
  });

  it('resize via updateRoomRect changes width and depth', () => {
    const plan = emptyPlan();
    const withRoom = addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 });
    initial(withRoom);
    const id = withRoom.floors[0]!.rooms![0]!.id;
    const resized = updateRoomRect(withRoom, id, { x: 0, y: 0, w: 14, h: 9 });
    useStore.getState().commit(resized);
    const out = useStore.getState().plan!.floors[0]!.rooms![0]!.polygon.outer;
    expect(out[1]!.x - out[0]!.x).toBeCloseTo(14);
    expect(out[2]!.y - out[1]!.y).toBeCloseTo(9);
  });

  it('rename updates the room name', () => {
    const plan = emptyPlan();
    const withRoom = addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 });
    initial(withRoom);
    const id = withRoom.floors[0]!.rooms![0]!.id;
    useStore.getState().commit(renameRoom(withRoom, id, 'Kids Room'));
    expect(useStore.getState().plan!.floors[0]!.rooms![0]!.name).toBe('Kids Room');
  });

  it('delete removes the room', () => {
    const plan = emptyPlan();
    const withRoom = addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 });
    initial(withRoom);
    const id = withRoom.floors[0]!.rooms![0]!.id;
    useStore.getState().commit(deleteRoom(withRoom, id));
    expect(useStore.getState().plan!.floors[0]!.rooms).toEqual([]);
  });

  it('markSaved clears dirty', () => {
    const plan = emptyPlan();
    initial(plan);
    useStore.getState().commit(addRoom(plan, 'bedroom', { x: 0, y: 0, w: 10, h: 10 }));
    useStore.getState().markSaved();
    expect(useStore.getState().editor.dirty).toBe(false);
  });

  it('view toggle flips one key', () => {
    useStore.getState().setView('grid', false);
    expect(useStore.getState().editor.view.grid).toBe(false);
    expect(useStore.getState().editor.view.labels).toBe(true);
  });
});
