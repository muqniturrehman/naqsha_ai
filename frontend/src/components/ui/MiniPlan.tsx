// Small SVG rendering of a plan: used for variant cards, the landing
// blueprint and the "AI is designing" animation. Road (y=0) is at the top,
// matching the 2D editor.
import type { Plan } from '@/types/plan';
import { rooms as planRooms } from '@/lib/geometry';
import { roomColor } from '@/lib/roomColors';

export interface MiniPlanProps {
  plan: Plan;
  variant?: 'color' | 'blueprint';
  labels?: boolean;
  animate?: boolean;          // draw rooms in one by one
  highlightIds?: string[];
  className?: string;
}

export function MiniPlan({
  plan,
  variant = 'color',
  labels = true,
  animate = false,
  highlightIds,
  className,
}: MiniPlanProps) {
  const W = plan.plot.width_ft;
  const D = plan.plot.depth_ft;
  const rooms = planRooms(plan);
  const bp = variant === 'blueprint';
  const pad = 1.5;
  return (
    <svg
      viewBox={`${-pad} ${-pad} ${W + pad * 2} ${D + pad * 2}`}
      className={className}
      role="img"
      aria-label="Floor plan preview"
    >
      <rect
        x={0}
        y={0}
        width={W}
        height={D}
        fill={bp ? 'none' : '#fff'}
        stroke={bp ? '#ccfbf1' : '#111827'}
        strokeWidth={0.35}
        strokeDasharray={bp ? '1 0.6' : undefined}
      />
      {rooms.map((r, i) => {
        const pts = r.polygon.outer.map((p) => `${p.x},${p.y}`).join(' ');
        const xs = r.polygon.outer.map((p) => p.x);
        const ys = r.polygon.outer.map((p) => p.y);
        const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
        const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
        const w = Math.max(...xs) - Math.min(...xs);
        const col = roomColor(r.type);
        const hi = highlightIds?.includes(r.id);
        const fs = Math.min(1.6, (w * 0.85) / Math.max(4, r.name.length * 0.56));
        return (
          <g
            key={r.id}
            className={animate ? 'mini-room-in' : undefined}
            style={animate ? { animationDelay: `${i * 160}ms` } : undefined}
          >
            <polygon
              points={pts}
              fill={bp ? 'rgba(204,251,241,0.06)' : hi ? '#fecaca' : col.fill}
              stroke={bp ? '#ccfbf1' : hi ? '#dc2626' : '#374151'}
              strokeWidth={bp ? 0.22 : hi ? 0.5 : 0.18}
              className={animate && bp ? 'mini-stroke-draw' : undefined}
            />
            {labels && fs > 0.55 && (
              <text
                x={cx}
                y={cy}
                textAnchor="middle"
                dominantBaseline="middle"
                fontSize={fs}
                fill={bp ? '#ccfbf1' : '#1f2937'}
                style={{ fontFamily: 'Inter, sans-serif', fontWeight: 500 }}
              >
                {r.name}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}
