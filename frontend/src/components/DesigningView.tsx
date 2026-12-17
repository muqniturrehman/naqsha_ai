// Step 2 of the guided flow: animated "AI is designing" view that replaces
// the old monospace log. Stages advance on a timer *and* on real SSE log
// events; the actual loop messages scroll underneath.
import { useEffect, useState } from 'react';
import { Check, Loader2, X } from 'lucide-react';
import { cancelGenerate, MIN_DESIGN_MS } from '@/hooks/useGenerate';
import { useStore } from '@/state/store';

const STAGES = [
  { title: 'Reading your brief', sub: 'Rooms, plot size, facing, must-haves' },
  { title: 'Finding reference layouts', sub: 'Nearest matches from the plan library' },
  { title: 'Drafting the floor plan', sub: 'Rooms, walls, doors, windows' },
  { title: 'Checking LDA bylaws & conventions', sub: 'Setbacks, coverage, light, circulation' },
  { title: 'Scoring and refining', sub: 'Deterministic 0–100 design score' },
];

// Wall segments of a generic 25x45 house sketch, drawn in sequence.
const SKETCH: [number, number, number, number][] = [
  [0, 0, 25, 0], [25, 0, 25, 45], [25, 45, 0, 45], [0, 45, 0, 0],
  [0, 12, 25, 12], [10, 0, 10, 12], [8, 12, 8, 28], [0, 22, 25, 22],
  [17, 22, 17, 28], [0, 28, 25, 28], [12, 28, 12, 45], [12, 40, 25, 40], [0, 38, 12, 38],
];

export function DesigningView() {
  const log = useStore((s) => s.gen.log);
  const briefText = useStore((s) => s.briefText);
  const [t, setT] = useState(0);

  useEffect(() => {
    const start = performance.now();
    let raf = 0;
    const tick = () => {
      setT(performance.now() - start);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  const timeStage = Math.min(STAGES.length - 1, Math.floor((t / MIN_DESIGN_MS) * STAGES.length));
  const stage = log.length > 0 ? Math.max(timeStage, 2) : timeStage;
  const pct = Math.min(96, (t / MIN_DESIGN_MS) * 100);

  return (
    <div className="flex h-full w-full items-center justify-center bg-brand-ink text-white">
      <div className="blueprint-grid pointer-events-none absolute inset-0 opacity-40" />
      <div className="relative grid w-full max-w-4xl items-center gap-10 px-8 md:grid-cols-[300px_1fr]">
        {/* Sketch */}
        <div className="relative mx-auto w-[220px] md:w-full">
          <svg viewBox="-2 -2 29 49" className="w-full">
            {SKETCH.map(([x1, y1, x2, y2], i) => (
              <line
                key={i}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke={i < 4 ? '#5eead4' : '#ccfbf1'}
                strokeWidth={i < 4 ? 0.5 : 0.28}
                strokeLinecap="round"
                className="sketch-line"
                style={{ animationDelay: `${i * 190}ms` }}
              />
            ))}
            <rect x="0" y="0" width="25" height="2.2" fill="#5eead4" opacity="0.18" className="scan-bar" />
          </svg>
          <div className="pointer-events-none absolute inset-0 rounded-xl ring-1 ring-teal-200/10" />
        </div>

        {/* Stages */}
        <div>
          <div className="text-xs font-medium uppercase tracking-[0.18em] text-teal-300">
            AI is designing
          </div>
          <h2 className="mt-2 text-2xl font-semibold tracking-tight">Drafting your 5-marla plan…</h2>
          {briefText && (
            <p className="mt-2 line-clamp-2 max-w-lg text-sm text-teal-50/70">“{briefText}”</p>
          )}

          <ol className="mt-6 space-y-3">
            {STAGES.map((s, i) => {
              const done = i < stage;
              const active = i === stage;
              return (
                <li key={s.title} className={`flex items-start gap-3 transition-opacity ${i > stage ? 'opacity-40' : ''}`}>
                  <span
                    className={`mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full border ${
                      done
                        ? 'border-teal-300 bg-teal-300 text-brand-ink'
                        : active
                          ? 'border-teal-300 text-teal-300'
                          : 'border-white/25 text-white/40'
                    }`}
                  >
                    {done ? (
                      <Check className="h-3.5 w-3.5" strokeWidth={3} />
                    ) : active ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <span className="text-[10px]">{i + 1}</span>
                    )}
                  </span>
                  <div>
                    <div className="text-sm font-medium">{s.title}</div>
                    <div className="text-xs text-teal-50/60">{s.sub}</div>
                  </div>
                </li>
              );
            })}
          </ol>

          <div className="mt-6 h-1.5 w-full max-w-md overflow-hidden rounded-full bg-white/10">
            <div
              className="h-full rounded-full bg-gradient-to-r from-teal-400 to-emerald-300 transition-[width] duration-200"
              style={{ width: `${pct}%` }}
            />
          </div>
          <div className="mt-3 flex max-w-md items-center justify-between text-xs text-teal-50/60">
            <span className="truncate pr-3">{log.at(-1)?.message ?? 'Starting the design loop…'}</span>
            <button
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-teal-50/80 hover:bg-white/10"
              onClick={cancelGenerate}
            >
              <X className="h-3.5 w-3.5" /> Cancel
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
