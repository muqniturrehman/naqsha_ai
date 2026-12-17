// Top-down furniture symbols for the 2D plan, drawn in the item's own frame:
// origin at the centre, width w along x, depth d along y, back at +d/2.
// The caller wraps this in a Group rotated by the item's rotation.
import { Circle, Ellipse, Group, Line, Rect } from 'react-konva';

const INK = '#3f3f46';
const SOFT = '#a1a1aa';

export function FurnitureSymbol({
  kind,
  w,
  d,
  px,
  selected,
}: {
  kind: string;
  w: number; // px
  d: number; // px
  px: number; // px per ft (for fixed-size details)
  selected?: boolean;
}) {
  const stroke = selected ? '#0f766e' : INK;
  const sw = selected ? 2 : 1;
  const x0 = -w / 2;
  const y0 = -d / 2;
  const box = (fill: string, r = 2) => (
    <Rect x={x0} y={y0} width={w} height={d} fill={fill} stroke={stroke} strokeWidth={sw} cornerRadius={r} />
  );

  switch (kind) {
    case 'double_bed':
    case 'single_bed': {
      const pillowH = 1.1 * px;
      const pillows = kind === 'double_bed' ? 2 : 1;
      const pw = (w - 0.6 * px - (pillows - 1) * 0.3 * px) / pillows;
      return (
        <Group>
          {box('#ffffff')}
          <Rect x={x0} y={d / 2 - 0.35 * px} width={w} height={0.35 * px} fill="#a47551" stroke={stroke} strokeWidth={sw} />
          {Array.from({ length: pillows }).map((_, i) => (
            <Rect
              key={i}
              x={x0 + 0.3 * px + i * (pw + 0.3 * px)}
              y={d / 2 - 0.5 * px - pillowH}
              width={pw}
              height={pillowH}
              cornerRadius={4}
              fill="#f8fafc"
              stroke={SOFT}
              strokeWidth={1}
            />
          ))}
          <Rect
            x={x0}
            y={y0}
            width={w}
            height={d * 0.58}
            fill={kind === 'double_bed' ? '#e9d5d9' : '#dbe5f0'}
            stroke={stroke}
            strokeWidth={sw}
          />
          <Line points={[x0, y0 + d * 0.58, x0 + w * 0.35, y0 + d * 0.5]} stroke={SOFT} strokeWidth={1} />
        </Group>
      );
    }
    case 'wardrobe':
      return (
        <Group>
          {box('#f5efe6', 1)}
          <Line points={[x0, y0, -x0, -y0]} stroke={SOFT} strokeWidth={1} />
          <Line points={[x0, -y0, -x0, y0]} stroke={SOFT} strokeWidth={1} />
          <Line points={[0, y0, 0, -y0]} stroke={stroke} strokeWidth={1} />
        </Group>
      );
    case 'side_table':
      return (
        <Group>
          {box('#f5efe6')}
          <Circle radius={Math.min(w, d) * 0.28} stroke={SOFT} strokeWidth={1} />
        </Group>
      );
    case 'dressing_table':
    case 'shelf':
      return (
        <Group>
          {box('#f5efe6', 1)}
          <Line points={[x0 + 2, d / 2 - 0.25 * px, -x0 - 2, d / 2 - 0.25 * px]} stroke={SOFT} strokeWidth={1} />
        </Group>
      );
    case 'desk':
      return (
        <Group>
          {box('#f5efe6', 1)}
          <Circle y={y0 - 0.9 * px} radius={0.75 * px} stroke={SOFT} strokeWidth={1} />
        </Group>
      );
    case 'sofa_3':
    case 'sofa_2':
    case 'armchair': {
      const back = 0.7 * px;
      const arm = 0.6 * px;
      const seats = kind === 'sofa_3' ? 3 : kind === 'sofa_2' ? 2 : 1;
      const sw2 = (w - 2 * arm) / seats;
      return (
        <Group>
          {box(kind === 'armchair' ? '#ede4da' : '#e4e7ec', 4)}
          <Rect x={x0} y={d / 2 - back} width={w} height={back} fill="#cbd2db" stroke={stroke} strokeWidth={sw} cornerRadius={3} />
          <Rect x={x0} y={y0} width={arm} height={d} fill="#cbd2db" stroke={stroke} strokeWidth={sw} cornerRadius={3} />
          <Rect x={-x0 - arm} y={y0} width={arm} height={d} fill="#cbd2db" stroke={stroke} strokeWidth={sw} cornerRadius={3} />
          {Array.from({ length: seats - 1 }).map((_, i) => (
            <Line
              key={i}
              points={[x0 + arm + (i + 1) * sw2, y0 + 2, x0 + arm + (i + 1) * sw2, d / 2 - back]}
              stroke={SOFT}
              strokeWidth={1}
            />
          ))}
        </Group>
      );
    }
    case 'coffee_table':
      return box('#efe7dc', 6);
    case 'tv_unit':
      return (
        <Group>
          {box('#e4e4e7', 1)}
          <Rect x={x0 + w * 0.1} y={d / 2 - 0.35 * px} width={w * 0.8} height={0.2 * px} fill="#18181b" />
        </Group>
      );
    case 'rug':
      return (
        <Group>
          <Rect x={x0} y={y0} width={w} height={d} fill="#f3d9c2" opacity={0.75} cornerRadius={2} />
          <Rect x={x0 + 4} y={y0 + 4} width={w - 8} height={d - 8} stroke="#d6a77a" strokeWidth={1} dash={[4, 3]} />
        </Group>
      );
    case 'dining_table': {
      const tw = w - 1.6 * px;
      const td = d - 3 * px;
      const chair = 1.4 * px;
      const xs = [-(w - 2.6 * px) / 2, 0, (w - 2.6 * px) / 2];
      return (
        <Group>
          {xs.flatMap((cx) => [
            <Rect key={`a${cx}`} x={cx - chair / 2} y={y0 + 0.1 * px} width={chair} height={chair} cornerRadius={3} fill="#ede4da" stroke={stroke} strokeWidth={1} />,
            <Rect key={`b${cx}`} x={cx - chair / 2} y={-y0 - chair - 0.1 * px} width={chair} height={chair} cornerRadius={3} fill="#ede4da" stroke={stroke} strokeWidth={1} />,
          ])}
          <Rect x={-tw / 2} y={-td / 2} width={tw} height={td} fill="#d6b48c" stroke={stroke} strokeWidth={sw} cornerRadius={3} />
        </Group>
      );
    }
    case 'counter': {
      const long = w >= d;
      const L = long ? w : d;
      const along = (t: number) => (long ? { x: x0 + t * w, y: 0 } : { x: 0, y: y0 + t * d });
      const hob = along(0.25);
      const sink = along(0.72);
      const r = 0.32 * px;
      return (
        <Group>
          {box('#f1f5f9', 1)}
          {L > 5 * px &&
            [[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([a, b], i) => (
              <Circle key={i} x={hob.x + a * 0.45 * px} y={hob.y + b * 0.45 * px} radius={r} stroke={INK} strokeWidth={1} />
            ))}
          {L > 3.5 * px && (
            <Rect
              x={sink.x - (long ? 0.8 : 0.6) * px}
              y={sink.y - (long ? 0.6 : 0.8) * px}
              width={(long ? 1.6 : 1.2) * px}
              height={(long ? 1.2 : 1.6) * px}
              cornerRadius={4}
              fill="#e2e8f0"
              stroke={INK}
              strokeWidth={1}
            />
          )}
        </Group>
      );
    }
    case 'stove':
      return (
        <Group>
          {box('#f1f5f9', 1)}
          {[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([a, b], i) => (
            <Circle key={i} x={a * w * 0.22} y={b * d * 0.22} radius={Math.min(w, d) * 0.15} stroke={INK} strokeWidth={1} />
          ))}
        </Group>
      );
    case 'sink':
    case 'basin':
      return (
        <Group>
          {box('#f8fafc', 2)}
          <Ellipse radiusX={w * 0.32} radiusY={d * 0.3} fill="#e2e8f0" stroke={INK} strokeWidth={1} />
        </Group>
      );
    case 'fridge':
      return (
        <Group>
          {box('#f4f4f5', 2)}
          <Line points={[x0 + 3, y0 + 3, -x0 - 3, -y0 - 3]} stroke={SOFT} strokeWidth={1} />
        </Group>
      );
    case 'wc':
      return (
        <Group>
          <Rect x={x0} y={d / 2 - 0.75 * px} width={w} height={0.75 * px} cornerRadius={3} fill="#f8fafc" stroke={stroke} strokeWidth={sw} />
          <Ellipse y={-0.3 * px} radiusX={w * 0.42} radiusY={(d - 0.75 * px) * 0.5} fill="#f8fafc" stroke={stroke} strokeWidth={sw} />
        </Group>
      );
    case 'shower':
      return (
        <Group>
          {box('#e0f2fe', 1)}
          <Line points={[x0, y0, -x0, -y0]} stroke="#7dd3fc" strokeWidth={1} />
          <Line points={[x0, -y0, -x0, y0]} stroke="#7dd3fc" strokeWidth={1} />
          <Circle radius={0.2 * px} fill="#64748b" />
        </Group>
      );
    case 'washing_machine':
      return (
        <Group>
          {box('#f8fafc', 2)}
          <Circle radius={Math.min(w, d) * 0.32} stroke={INK} strokeWidth={1} />
        </Group>
      );
    case 'car':
      return (
        <Group>
          <Rect x={x0 + 0.2 * px} y={y0} width={w - 0.4 * px} height={d} cornerRadius={0.9 * px} fill="#dbe4f0" stroke={stroke} strokeWidth={sw} />
          <Rect x={x0 + 0.7 * px} y={y0 + d * 0.28} width={w - 1.4 * px} height={d * 0.42} cornerRadius={0.5 * px} fill="#b9c8dc" stroke={stroke} strokeWidth={1} />
          <Line points={[x0 + 0.7 * px, y0 + d * 0.36, -x0 - 0.7 * px, y0 + d * 0.36]} stroke={stroke} strokeWidth={1} />
          <Line points={[x0 + 0.7 * px, y0 + d * 0.62, -x0 - 0.7 * px, y0 + d * 0.62]} stroke={stroke} strokeWidth={1} />
        </Group>
      );
    case 'plant':
      return (
        <Group>
          <Circle radius={Math.min(w, d) / 2} fill="#86b97c" stroke="#3f7d32" strokeWidth={1} />
          <Circle x={-w * 0.12} y={-d * 0.1} radius={Math.min(w, d) * 0.22} fill="#a6cf98" />
          <Circle x={w * 0.14} y={d * 0.12} radius={Math.min(w, d) * 0.16} fill="#5e9e50" />
        </Group>
      );
    case 'charpai':
      return (
        <Group>
          {box('#f0dcb8', 1)}
          {Array.from({ length: 6 }).map((_, i) => (
            <Line key={`h${i}`} points={[x0, y0 + ((i + 1) * d) / 7, -x0, y0 + ((i + 1) * d) / 7]} stroke="#c8a06a" strokeWidth={1} />
          ))}
          {Array.from({ length: 3 }).map((_, i) => (
            <Line key={`v${i}`} points={[x0 + ((i + 1) * w) / 4, y0, x0 + ((i + 1) * w) / 4, -y0]} stroke="#c8a06a" strokeWidth={1} />
          ))}
        </Group>
      );
    case 'prayer_mat':
      return (
        <Group>
          {box('#bbd8bf', 1)}
          <Line
            points={[-w * 0.25, d / 2 - 0.2 * px, -w * 0.25, d * 0.25, 0, d * 0.12, w * 0.25, d * 0.25, w * 0.25, d / 2 - 0.2 * px]}
            stroke="#166534"
            strokeWidth={1}
          />
        </Group>
      );
    default:
      return box('#f4f4f5');
  }
}
