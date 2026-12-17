import { describe, it, expect } from 'vitest';
import { parseFtIn, snapToGrid } from './ftin';

describe('parseFtIn', () => {
  const cases: Array<[string, number]> = [
    ['12', 12],
    ['12.5', 12.5],
    ["12'", 12],
    ["12'6", 12.5],
    ['12\'6"', 12.5],
    ['12-6', 12.5],
    ['12 ft 6 in', 12.5],
    ['12ft6in', 12.5],
    ['36in', 3],
    ['36"', 3],
    ['0', 0],
  ];
  for (const [input, expected] of cases) {
    it(`parses ${JSON.stringify(input)} → ${expected}`, () => {
      const got = parseFtIn(input);
      expect(got).not.toBeNull();
      expect(got!).toBeCloseTo(expected, 6);
    });
  }

  it('returns null for garbage', () => {
    expect(parseFtIn('abc')).toBeNull();
    expect(parseFtIn('')).toBeNull();
    expect(parseFtIn("12' 6' 3'")).toBeNull();
  });
});

describe('snapToGrid', () => {
  it('rounds to nearest multiple', () => {
    expect(snapToGrid(12.3, 0.5)).toBeCloseTo(12.5);
    expect(snapToGrid(12.74, 0.5)).toBeCloseTo(12.5);
    expect(snapToGrid(12.76, 0.5)).toBeCloseTo(13.0);
  });
  it('is identity when grid <= 0', () => {
    expect(snapToGrid(12.345, 0)).toBe(12.345);
  });
});
