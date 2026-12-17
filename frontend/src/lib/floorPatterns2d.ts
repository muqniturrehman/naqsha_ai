// Small tileable canvases used as floor finishes on the 2D plan. Each
// pattern is 40 px square and stands for 2 ft x 2 ft on the plan; the
// canvas scales it with the zoom level.
import type { RoomType } from '@/types/plan';

export const PATTERN_PX = 40;
export const PATTERN_FT = 2;

type PatternName = 'wood' | 'tile' | 'smalltile' | 'marble' | 'concrete' | 'brick' | 'grass';

const cache = new Map<string, HTMLCanvasElement>();

function make(name: PatternName, base: string): HTMLCanvasElement {
  const key = `${name}|${base}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const c = document.createElement('canvas');
  c.width = PATTERN_PX;
  c.height = PATTERN_PX;
  const g = c.getContext('2d');
  if (!g) return c;
  g.fillStyle = base;
  g.fillRect(0, 0, 40, 40);
  g.lineWidth = 1;
  if (name === 'wood') {
    g.strokeStyle = 'rgba(120, 82, 45, 0.18)';
    for (let y = 0; y <= 40; y += 10) {
      g.beginPath(); g.moveTo(0, y + 0.5); g.lineTo(40, y + 0.5); g.stroke();
    }
    [[12, 0], [32, 10], [6, 20], [24, 30]].forEach(([x, y]) => {
      g.beginPath(); g.moveTo(x + 0.5, y); g.lineTo(x + 0.5, y + 10); g.stroke();
    });
  } else if (name === 'tile' || name === 'smalltile') {
    const step = name === 'tile' ? 20 : 10;
    g.strokeStyle = 'rgba(100, 116, 139, 0.22)';
    for (let v = 0; v <= 40; v += step) {
      g.beginPath(); g.moveTo(v + 0.5, 0); g.lineTo(v + 0.5, 40); g.stroke();
      g.beginPath(); g.moveTo(0, v + 0.5); g.lineTo(40, v + 0.5); g.stroke();
    }
  } else if (name === 'marble') {
    g.strokeStyle = 'rgba(120, 113, 108, 0.14)';
    g.beginPath(); g.moveTo(0, 0.5); g.lineTo(40, 0.5); g.moveTo(0.5, 0); g.lineTo(0.5, 40); g.stroke();
    g.strokeStyle = 'rgba(120, 113, 108, 0.12)';
    g.beginPath(); g.moveTo(4, 30); g.bezierCurveTo(14, 22, 22, 34, 38, 12); g.stroke();
  } else if (name === 'concrete') {
    for (let i = 0; i < 26; i += 1) {
      g.fillStyle = `rgba(80, 80, 80, ${0.05 + ((i * 37) % 7) / 100})`;
      g.fillRect((i * 17) % 40, (i * 29) % 40, 1.5, 1.5);
    }
  } else if (name === 'brick') {
    g.strokeStyle = 'rgba(154, 84, 44, 0.3)';
    for (let y = 0; y < 40; y += 10) {
      g.beginPath(); g.moveTo(0, y + 0.5); g.lineTo(40, y + 0.5); g.stroke();
      const off = (y / 10) % 2 === 0 ? 0 : 10;
      for (let x = off; x <= 40; x += 20) {
        g.beginPath(); g.moveTo(x + 0.5, y); g.lineTo(x + 0.5, y + 10); g.stroke();
      }
    }
  } else if (name === 'grass') {
    g.strokeStyle = 'rgba(63, 125, 50, 0.35)';
    for (let i = 0; i < 18; i += 1) {
      const x = (i * 23) % 40;
      const y = (i * 13) % 40;
      g.beginPath(); g.moveTo(x, y + 3); g.lineTo(x + 1.5, y); g.stroke();
    }
  }
  cache.set(key, c);
  return c;
}

export const FLOOR: Record<string, { pattern: PatternName; base: string }> = {
  bedroom: { pattern: 'wood', base: '#efe0c8' },
  master_bedroom: { pattern: 'wood', base: '#ecd9bd' },
  servant_quarter: { pattern: 'tile', base: '#eee7dc' },
  drawing_room: { pattern: 'marble', base: '#f2eee8' },
  tv_lounge: { pattern: 'tile', base: '#efebe4' },
  dining: { pattern: 'tile', base: '#efebe4' },
  lobby: { pattern: 'tile', base: '#f0ede7' },
  kitchen: { pattern: 'smalltile', base: '#e9eef1' },
  bathroom: { pattern: 'smalltile', base: '#dde9f0' },
  attached_bath: { pattern: 'smalltile', base: '#dde9f0' },
  laundry: { pattern: 'smalltile', base: '#e3edf2' },
  car_porch: { pattern: 'concrete', base: '#e4e3df' },
  open_courtyard: { pattern: 'brick', base: '#efd9c4' },
  lawn: { pattern: 'grass', base: '#cfe6c0' },
  stair: { pattern: 'marble', base: '#efefec' },
  store: { pattern: 'tile', base: '#ebe9e5' },
  prayer_room: { pattern: 'marble', base: '#f1ecdc' },
  other: { pattern: 'tile', base: '#efede9' },
};

export function floorFor(type: RoomType | string) {
  const f = FLOOR[type] ?? FLOOR.other;
  return { ...f, image: make(f.pattern, f.base) };
}

export function grassImage() {
  return make('grass', '#d5e8c6');
}
