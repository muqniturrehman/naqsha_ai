import { describe, expect, it } from 'vitest';
import { snapMoveRect, snapResizeRect } from './edit';

const PLOT = { width_ft: 25, depth_ft: 45 };

describe('snapMoveRect', () => {
  it('snaps to grid in isolation', () => {
    const r = snapMoveRect(
      { plot: PLOT, rooms: [], gridFt: 0.5 },
      { x: 3.2, y: 4.8, w: 10, h: 10 },
    );
    expect(r.x).toBeCloseTo(3.0);
    expect(r.y).toBeCloseTo(5.0);
  });

  it('snaps to a neighbour edge within tolerance', () => {
    const r = snapMoveRect(
      {
        plot: PLOT,
        rooms: [{ id: 'other', rect: { x: 10, y: 0, w: 5, h: 5 } }],
        gridFt: 0.5,
      },
      { x: 10.12, y: 0, w: 5, h: 5 }, // left edge just past 10
    );
    expect(r.x).toBeCloseTo(10);
  });

  it('clamps to plot', () => {
    const r = snapMoveRect(
      { plot: PLOT, rooms: [], gridFt: 0.5 },
      { x: 30, y: 60, w: 10, h: 10 },
    );
    expect(r.x).toBeCloseTo(15);   // 25 - 10
    expect(r.y).toBeCloseTo(35);   // 45 - 10
  });
});

describe('snapResizeRect', () => {
  it('right edge extends to pointer, snapped to grid', () => {
    const r = snapResizeRect(
      { plot: PLOT, rooms: [], gridFt: 0.5 },
      { x: 0, y: 0, w: 10, h: 10 },
      'right',
      { x: 12.7, y: 5 },
    );
    expect(r.x).toBe(0);
    expect(r.w).toBeCloseTo(12.5);
  });

  it('left edge keeps right fixed', () => {
    const r = snapResizeRect(
      { plot: PLOT, rooms: [], gridFt: 0.5 },
      { x: 5, y: 0, w: 10, h: 10 }, // right at 15
      'left',
      { x: 3, y: 5 },
    );
    expect(r.x).toBeCloseTo(3);
    expect(r.x + r.w).toBeCloseTo(15);
  });

  it('refuses to shrink below 2 ft', () => {
    const r = snapResizeRect(
      { plot: PLOT, rooms: [], gridFt: 0.5 },
      { x: 0, y: 0, w: 10, h: 10 },
      'right',
      { x: 0.5, y: 5 },
    );
    expect(r.w).toBeGreaterThanOrEqual(2);
  });
});
