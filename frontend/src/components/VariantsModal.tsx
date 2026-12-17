// Side-by-side comparison of 3 design variants (score, area, cost).
import { useEffect } from 'react';
import { Award, Check, Layers, Loader2, X } from 'lucide-react';
import { prefetchVariants } from '@/hooks/useGenerate';
import { fmtPkr } from '@/lib/money';
import { useStore } from '@/state/store';
import { useVariants } from '@/state/variants';
import type { Variant } from '@/types/extra';
import { ScoreDial } from './Scorecard';
import { MiniPlan } from './ui/MiniPlan';

type Metric = { label: string; get: (v: Variant) => number; fmt: (n: number) => string; better: 'hi' | 'lo' | 'none' };

const METRICS: Metric[] = [
  { label: 'Design score', get: (v) => v.score.total ?? 0, fmt: (n) => n.toFixed(1), better: 'hi' },
  { label: 'Covered area', get: (v) => v.covered_area_sqft, fmt: (n) => `${n.toFixed(0)} sq ft`, better: 'hi' },
  { label: 'Ground coverage', get: (v) => v.coverage_pct, fmt: (n) => `${n.toFixed(1)}%`, better: 'none' },
  { label: 'Est. cost (Standard)', get: (v) => v.cost_standard_pkr, fmt: (n) => fmtPkr(n), better: 'lo' },
  { label: 'Legal issues', get: (v) => v.legal_fails, fmt: (n) => `${n}`, better: 'lo' },
  { label: 'Advice issues', get: (v) => v.advice_fails, fmt: (n) => `${n}`, better: 'lo' },
];

export function VariantsModal() {
  const open = useStore((s) => s.ui.variantsOpen);
  const setUi = useStore((s) => s.setUi);
  const setPlan = useStore((s) => s.setPlan);
  const currentId = useStore((s) => s.plan?.meta.plan_id);
  const { items, busy, error } = useVariants();

  useEffect(() => {
    if (open && !items && !busy) prefetchVariants();
  }, [open, items, busy]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setUi({ variantsOpen: false });
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, setUi]);

  if (!open) return null;

  const best = (m: Metric) => {
    if (!items?.length || m.better === 'none') return null;
    const vals = items.map(m.get);
    const target = m.better === 'hi' ? Math.max(...vals) : Math.min(...vals);
    return vals.filter((v) => v === target).length === vals.length ? null : target;
  };

  function use(v: Variant) {
    setPlan(v.plan, v.report);
    setUi({ variantsOpen: false, liveScore: v.score });
    useStore.getState().pushToast({ kind: 'info', title: 'Variant applied', message: `${v.label} is now on the canvas. Undo history was reset.` });
  }

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-ink/50 p-4 backdrop-blur-sm" onClick={() => setUi({ variantsOpen: false })}>
      <div className="max-h-full w-full max-w-6xl overflow-auto rounded-2xl bg-paper shadow-2xl" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Compare variants">
        <div className="flex items-center justify-between border-b border-line px-6 py-4">
          <div>
            <div className="flex items-center gap-2 text-lg font-semibold text-ink">
              <Layers className="h-5 w-5 text-brand" /> Compare 3 design variants
            </div>
            <p className="text-xs text-ink-muted">
              Same brief, three layouts. Every variant is checked and scored by the same rule engine.
            </p>
          </div>
          <button className="rounded-lg p-2 hover:bg-surface-hover" onClick={() => setUi({ variantsOpen: false })} aria-label="Close">
            <X className="h-5 w-5" />
          </button>
        </div>

        {error && <div className="p-6 text-sm text-fail">{error}</div>}
        {!items && !error && (
          <div className="flex items-center justify-center gap-2 p-16 text-sm text-ink-muted">
            <Loader2 className="h-4 w-4 animate-spin" /> Generating variants…
          </div>
        )}
        {items && (
          <div className="grid gap-4 p-6 md:grid-cols-3">
            {items.map((v) => {
              const isCurrent = v.plan.meta.plan_id === currentId;
              const isTop = (v.score.total ?? 0) === Math.max(...items.map((x) => x.score.total ?? 0));
              return (
                <div key={v.key} data-variant={v.key} className={`flex flex-col rounded-2xl border bg-white p-4 ${isTop ? 'border-brand ring-2 ring-brand/15' : 'border-line'}`}>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="font-semibold text-ink">{v.label}</div>
                      <div className="text-[11px] text-ink-muted">{v.source}</div>
                    </div>
                    {isTop && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-2 py-0.5 text-[10px] font-semibold text-brand">
                        <Award className="h-3 w-3" /> Top score
                      </span>
                    )}
                  </div>
                  <div className="mt-3 flex items-center gap-3">
                    <MiniPlan plan={v.plan} className="h-48 w-auto flex-1" />
                    <ScoreDial score={v.score.total ?? null} size={84} />
                  </div>
                  <dl className="mt-3 divide-y divide-line text-xs">
                    {METRICS.map((m) => {
                      const val = m.get(v);
                      const isBest = best(m) === val;
                      return (
                        <div key={m.label} className="flex justify-between py-1.5">
                          <dt className="text-ink-soft">{m.label}</dt>
                          <dd className={`tabular-nums ${isBest ? 'font-semibold text-brand' : 'text-ink'}`}>
                            {m.fmt(val)}
                            {isBest && ' ★'}
                          </dd>
                        </div>
                      );
                    })}
                  </dl>
                  <button className={`mt-3 ${isCurrent ? 'btn' : 'btn-primary'} w-full`} disabled={isCurrent} onClick={() => use(v)}>
                    {isCurrent ? (
                      <>
                        <Check className="h-4 w-4" /> On canvas
                      </>
                    ) : (
                      'Use this variant'
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        )}
        <p className="px-6 pb-5 text-[11px] text-ink-muted">
          ★ = best on that metric. Costs are indicative (Standard tier). Variants B and C come from the
          nearest distinct reference layouts, adapted to your plot.
        </p>
      </div>
    </div>
  );
}
