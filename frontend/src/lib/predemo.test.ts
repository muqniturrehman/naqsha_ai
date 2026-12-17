import { describe, expect, it } from 'vitest';
import { detectFacing } from './facing';
import { fmtPkr } from './money';
import { DEMO_BRIEFS } from './demoBriefs';

describe('detectFacing', () => {
  it.each([
    ['5 marla, south-facing, 3 bed', 'S'],
    ['north facing house with sehan', 'N'],
    ['plot facing east, 2 bed', 'E'],
    ['5 marla north-east facing', 'NE'],
    ['NW facing corner', 'NW'],
  ])('%s -> %s', (text, want) => {
    expect(detectFacing(text)).toBe(want);
  });
  it('returns null when the brief does not say', () => {
    expect(detectFacing('3 bedrooms, drawing room, car porch')).toBeNull();
    expect(detectFacing('east wing kitchen')).toBeNull();
  });
});

describe('fmtPkr', () => {
  it('uses lakh and crore', () => {
    expect(fmtPkr(5_582_500)).toBe('PKR 55.8 lakh');
    expect(fmtPkr(13_800_000)).toBe('PKR 1.38 crore');
    expect(fmtPkr(42_000)).toBe('PKR 42,000');
  });
});

describe('demo briefs', () => {
  it('state their facing in the text so the cache and parser agree', () => {
    expect(DEMO_BRIEFS).toHaveLength(3);
    for (const d of DEMO_BRIEFS) expect(detectFacing(d.text)).toBe(d.facing);
  });
});
