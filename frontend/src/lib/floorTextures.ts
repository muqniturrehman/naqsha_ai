// Procedural floor textures by room type, drawn on a canvas at runtime so the
// 3D view needs no image downloads (works offline for the demo).
import * as THREE from 'three';

export type FloorKind = 'wood' | 'marble' | 'ceramic' | 'kitchen' | 'concrete' | 'grass' | 'brick';

/** Size in feet that one texture tile covers. */
export const TILE_FT: Record<FloorKind, number> = {
  wood: 4,
  marble: 4,
  ceramic: 2,
  kitchen: 3,
  concrete: 8,
  grass: 6,
  brick: 3,
};

export const FLOOR_BY_ROOM: Record<string, FloorKind> = {
  bedroom: 'wood',
  master_bedroom: 'wood',
  servant_quarter: 'concrete',
  drawing_room: 'marble',
  tv_lounge: 'marble',
  dining: 'marble',
  lobby: 'marble',
  prayer_room: 'marble',
  bathroom: 'ceramic',
  attached_bath: 'ceramic',
  laundry: 'ceramic',
  kitchen: 'kitchen',
  car_porch: 'concrete',
  store: 'concrete',
  stair: 'concrete',
  lawn: 'grass',
  open_courtyard: 'brick',
};

export const FLOOR_LABEL: Record<FloorKind, string> = {
  wood: 'Wooden flooring',
  marble: 'Marble',
  ceramic: 'Anti-slip ceramic',
  kitchen: 'Porcelain tiles',
  concrete: 'Concrete / tuff tiles',
  grass: 'Lawn',
  brick: 'Brick paving',
};

// Deterministic PRNG so textures are identical every load.
function rng(seed: number) {
  let s = seed;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

function draw(kind: FloorKind): HTMLCanvasElement {
  const N = 256;
  const c = document.createElement('canvas');
  c.width = c.height = N;
  const g = c.getContext('2d')!;
  const r = rng(kind.length * 7919 + 13);
  switch (kind) {
    case 'wood': {
      const plank = N / 4;
      for (let i = 0; i < 4; i++) {
        const base = 150 + Math.floor(r() * 30);
        g.fillStyle = `rgb(${base + 40},${base - 10},${base - 60})`;
        g.fillRect(i * plank, 0, plank, N);
        for (let k = 0; k < 18; k++) {
          g.strokeStyle = `rgba(90,50,20,${0.08 + r() * 0.12})`;
          g.lineWidth = 1;
          const x = i * plank + r() * plank;
          g.beginPath();
          g.moveTo(x, 0);
          g.bezierCurveTo(x + 4, N / 3, x - 4, (2 * N) / 3, x + 2, N);
          g.stroke();
        }
        g.fillStyle = 'rgba(60,35,15,0.55)';
        g.fillRect(i * plank, 0, 1.5, N);
        g.fillRect(i * plank, (r() * N) | 0, plank, 1.5);
      }
      break;
    }
    case 'marble': {
      g.fillStyle = '#f3f1ec';
      g.fillRect(0, 0, N, N);
      for (let k = 0; k < 9; k++) {
        g.strokeStyle = `rgba(140,135,125,${0.12 + r() * 0.2})`;
        g.lineWidth = 0.6 + r() * 1.4;
        g.beginPath();
        let x = r() * N;
        let y = 0;
        g.moveTo(x, y);
        while (y < N) {
          x += (r() - 0.5) * 30;
          y += 10 + r() * 20;
          g.lineTo(x, y);
        }
        g.stroke();
      }
      g.strokeStyle = 'rgba(120,115,105,0.35)';
      g.lineWidth = 1.5;
      g.strokeRect(0, 0, N / 2, N / 2);
      g.strokeRect(N / 2, N / 2, N / 2, N / 2);
      g.strokeRect(N / 2, 0, N / 2, N / 2);
      g.strokeRect(0, N / 2, N / 2, N / 2);
      break;
    }
    case 'ceramic':
    case 'kitchen': {
      const n = kind === 'ceramic' ? 4 : 3;
      const t = N / n;
      for (let i = 0; i < n; i++)
        for (let j = 0; j < n; j++) {
          const v = Math.floor(r() * 10);
          g.fillStyle =
            kind === 'ceramic'
              ? `rgb(${205 + v},${222 + v},${230 + v})`
              : (i + j) % 2
                ? `rgb(${226 + v},${214 + v},${190 + v})`
                : `rgb(${206 + v},${190 + v},${165 + v})`;
          g.fillRect(i * t, j * t, t, t);
        }
      g.strokeStyle = 'rgba(255,255,255,0.9)';
      g.lineWidth = 3;
      for (let i = 0; i <= n; i++) {
        g.beginPath();
        g.moveTo(i * t, 0);
        g.lineTo(i * t, N);
        g.moveTo(0, i * t);
        g.lineTo(N, i * t);
        g.stroke();
      }
      break;
    }
    case 'concrete': {
      g.fillStyle = '#b9b6b0';
      g.fillRect(0, 0, N, N);
      for (let k = 0; k < 2500; k++) {
        const v = 150 + Math.floor(r() * 70);
        g.fillStyle = `rgba(${v},${v},${v - 5},0.35)`;
        g.fillRect(r() * N, r() * N, 2, 2);
      }
      g.strokeStyle = 'rgba(90,90,90,0.35)';
      g.lineWidth = 2;
      g.strokeRect(0, 0, N, N);
      break;
    }
    case 'grass': {
      g.fillStyle = '#5c9a3c';
      g.fillRect(0, 0, N, N);
      for (let k = 0; k < 3500; k++) {
        const gr = 110 + Math.floor(r() * 80);
        g.strokeStyle = `rgba(${gr - 60},${gr},${gr - 80},0.6)`;
        const x = r() * N;
        const y = r() * N;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x + (r() - 0.5) * 3, y - 3 - r() * 4);
        g.stroke();
      }
      break;
    }
    case 'brick': {
      const bh = N / 8;
      const bw = N / 4;
      g.fillStyle = '#d9cfc0';
      g.fillRect(0, 0, N, N);
      for (let row = 0; row < 8; row++) {
        const off = row % 2 ? bw / 2 : 0;
        for (let col = -1; col < 5; col++) {
          const v = Math.floor(r() * 30);
          g.fillStyle = `rgb(${170 + v},${92 + v / 2},${64 + v / 3})`;
          g.fillRect(col * bw + off + 2, row * bh + 2, bw - 4, bh - 4);
        }
      }
      break;
    }
  }
  return c;
}

const cache = new Map<FloorKind, THREE.CanvasTexture>();

/** A texture for `kind` repeated to cover a w x d ft floor. */
export function floorTexture(kind: FloorKind, wFt: number, dFt: number): THREE.Texture {
  let base = cache.get(kind);
  if (!base) {
    base = new THREE.CanvasTexture(draw(kind));
    base.colorSpace = THREE.SRGBColorSpace;
    base.anisotropy = 4;
    cache.set(kind, base);
  }
  const t = base.clone();
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(wFt / TILE_FT[kind], dFt / TILE_FT[kind]);
  t.needsUpdate = true;
  return t;
}
