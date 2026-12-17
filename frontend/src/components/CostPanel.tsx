// Indicative PKR cost + grey-structure materials for the current plan.
import { Banknote, BrickWall, Hammer, Info, RotateCcw } from 'lucide-react';
import { useEstimate } from '@/hooks/useEstimate';
import { fmtInt, fmtPkr } from '@/lib/money';
import { useStore, type CostTier } from '@/state/store';

export function CostPanel() {
  const { data, error } = useEstimate();
  const tier = useStore((s) => s.ui.costTier);
  const customRate = useStore((s) => s.ui.customRate);
  const setUi = useStore((s) => s.setUi);

  if (error) return <div className="text-sm text-fail">{error}</div>;
  if (!data) return <div className="text-sm text-ink-muted">Estimating…</div>;
  const c = data.cost;
  const greyPct = c.total ? Math.min(100, (100 * c.grey_structure_total) / c.total) : 0;

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-gradient-to-br from-brand to-brand-ink p-4 text-white">
        <div className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-teal-100/80">
          <Banknote className="h-3.5 w-3.5" /> Indicative construction cost
        </div>
        <div className="mt-1 text-3xl font-semibold tracking-tight" data-testid="cost-total">
          {fmtPkr(c.total)}
        </div>
        <div className="mt-1 text-xs text-teal-50/80">
          {fmtInt(c.costed_area_sqft)} sq ft built-up × PKR {fmtInt(c.rate_per_sqft)}/sq ft
        </div>
        <div className="mt-3 flex h-2 overflow-hidden rounded-full bg-white/15">
          <div className="bg-teal-300" style={{ width: `${greyPct}%` }} />
        </div>
        <div className="mt-1.5 flex justify-between text-[11px] text-teal-50/80">
          <span>Grey structure {fmtPkr(c.grey_structure_total)}</span>
          <span>Finishing &amp; services {fmtPkr(c.finishing_and_services)}</span>
        </div>
      </div>

      <div>
        <div className="label mb-1.5">Finish level</div>
        <div className="grid grid-cols-3 gap-1 rounded-xl bg-surface-hover p-1">
          {c.tiers.map((t) => (
            <button
              key={t.key}
              title={t.note}
              onClick={() => setUi({ costTier: t.key as CostTier, customRate: null })}
              className={`rounded-lg px-2 py-1.5 text-center text-xs ${
                tier === t.key ? 'bg-white font-semibold text-brand shadow-sm' : 'text-ink-soft hover:text-ink'
              }`}
            >
              {t.label}
              <span className="block text-[10px] font-normal text-ink-muted">
                {fmtInt(t.rate_per_sqft)}/sq ft
              </span>
            </button>
          ))}
        </div>
        <label className="mt-2 flex items-center gap-2 text-xs text-ink-soft">
          Rate per sq ft (PKR)
          <input
            type="number"
            min={500}
            step={100}
            className="input !w-28 text-right tabular-nums"
            value={customRate ?? c.rate_per_sqft}
            onChange={(e) => {
              const v = parseFloat(e.target.value);
              setUi({ customRate: Number.isFinite(v) && v > 0 ? v : null });
            }}
            aria-label="Rate per square foot"
          />
          {customRate != null && (
            <button className="text-ink-muted hover:text-ink" title="Reset to tier rate" onClick={() => setUi({ customRate: null })}>
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          )}
        </label>
      </div>

      <div>
        <div className="label mb-1.5 flex items-center gap-1">
          <BrickWall className="h-3.5 w-3.5" /> Grey-structure materials
        </div>
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-[10px] uppercase tracking-wide text-ink-muted">
              <th className="py-1 font-medium">Item</th>
              <th className="py-1 text-right font-medium">Qty</th>
              <th className="py-1 text-right font-medium">PKR</th>
            </tr>
          </thead>
          <tbody>
            {c.materials.map((m) => (
              <tr key={m.key} className="border-t border-line">
                <td className="py-1.5 text-ink">{m.label}</td>
                <td className="py-1.5 text-right tabular-nums text-ink-soft">
                  {fmtInt(m.qty)} {m.unit}
                </td>
                <td className="py-1.5 text-right tabular-nums">{fmtPkr(m.cost, true)}</td>
              </tr>
            ))}
            <tr className="border-t border-line">
              <td className="py-1.5 text-ink">
                <span className="inline-flex items-center gap-1">
                  <Hammer className="h-3 w-3" /> Labour
                </span>
              </td>
              <td className="py-1.5 text-right tabular-nums text-ink-soft">{fmtInt(c.labour_per_sqft)}/sq ft</td>
              <td className="py-1.5 text-right tabular-nums">{fmtPkr(c.labour_total, true)}</td>
            </tr>
            <tr className="border-t-2 border-ink/10 font-semibold">
              <td className="py-1.5">Grey structure subtotal</td>
              <td />
              <td className="py-1.5 text-right tabular-nums">{fmtPkr(c.grey_structure_total, true)}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <p className="flex gap-1.5 rounded-lg bg-amber-50 p-2 text-[11px] leading-snug text-amber-800">
        <Info className="mt-px h-3.5 w-3.5 shrink-0" />
        {c.disclaimer} Rates are editable in backend/app/estimate/rates_lahore.yaml.
      </p>
    </div>
  );
}
