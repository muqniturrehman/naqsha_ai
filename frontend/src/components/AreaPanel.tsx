// Room-by-room area schedule with plot coverage and FAR.
import { useEstimate } from '@/hooks/useEstimate';
import { roomColor } from '@/lib/roomColors';
import { useStore } from '@/state/store';
import type { RuleLimit } from '@/types/extra';

function Meter({
  label,
  value,
  shown,
  limit,
  max,
}: {
  label: string;
  value: number;
  shown: string;
  limit?: RuleLimit | null;
  max: number;
}) {
  const over = limit ? value > limit.limit : false;
  const pct = Math.min(100, (100 * value) / max);
  const lpct = limit ? Math.min(100, (100 * limit.limit) / max) : null;
  return (
    <div className="rounded-xl border border-line bg-white p-2.5">
      <div className="flex items-baseline justify-between">
        <span className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">{label}</span>
        <span className={`text-lg font-semibold tabular-nums ${over ? 'text-fail' : 'text-ink'}`}>{shown}</span>
      </div>
      <div className="relative mt-1.5 h-1.5 rounded-full bg-surface-hover">
        <div className={`h-full rounded-full ${over ? 'bg-fail' : 'bg-brand'}`} style={{ width: `${pct}%` }} />
        {lpct != null && <div className="absolute -top-1 h-3.5 w-0.5 bg-ink" style={{ left: `${lpct}%` }} />}
      </div>
      <div className="mt-1 text-[10px] text-ink-muted">
        {limit ? (
          <>
            Limit {limit.limit}
            {label === 'Coverage' ? '%' : ''}{' '}
            {limit.provisional && <span className="font-medium text-provisional">· Provisional</span>}
          </>
        ) : (
          'No rule loaded'
        )}
      </div>
    </div>
  );
}

export function AreaPanel() {
  const { data, error } = useEstimate();
  const highlight = useStore((s) => s.highlight);
  const select = useStore((s) => s.select);
  if (error) return <div className="text-sm text-fail">{error}</div>;
  if (!data) return <div className="text-sm text-ink-muted">Measuring…</div>;
  const s = data.schedule;
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2">
        <Meter label="Coverage" value={s.coverage_pct} shown={`${s.coverage_pct.toFixed(1)}%`} limit={s.coverage_limit} max={100} />
        <Meter label="FAR" value={s.far} shown={s.far.toFixed(2)} limit={s.far_limit} max={Math.max(2, (s.far_limit?.limit ?? 1) * 1.2)} />
      </div>
      <div className="grid grid-cols-3 gap-2 text-center text-xs">
        {[
          ['Plot', `${s.plot_area_sqft.toFixed(0)} sq ft`, `${s.plot_marla} marla`],
          ['Covered', `${s.covered_area_sqft.toFixed(0)} sq ft`, 'ground floor'],
          ['Rooms', `${s.rows.length}`, `${s.total_room_area_sqft.toFixed(0)} sq ft`],
        ].map(([k, v, sub]) => (
          <div key={k} className="rounded-lg bg-surface-hover px-1 py-2">
            <div className="text-[10px] uppercase tracking-wide text-ink-muted">{k}</div>
            <div className="font-semibold tabular-nums text-ink">{v}</div>
            <div className="text-[10px] text-ink-muted">{sub}</div>
          </div>
        ))}
      </div>
      <table className="w-full text-xs">
        <thead>
          <tr className="text-left text-[10px] uppercase tracking-wide text-ink-muted">
            <th className="py-1 font-medium">Room</th>
            <th className="py-1 font-medium">Size</th>
            <th className="py-1 text-right font-medium">Sq ft</th>
            <th className="py-1 text-right font-medium">%</th>
          </tr>
        </thead>
        <tbody>
          {s.rows.map((r) => (
            <tr
              key={r.room_id}
              className="cursor-pointer border-t border-line hover:bg-surface-hover"
              onClick={() => {
                select({ kind: 'room', id: r.room_id });
                highlight({ room_ids: [r.room_id] });
              }}
            >
              <td className="py-1.5">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm" style={{ background: roomColor(r.type).fill, outline: `1px solid ${roomColor(r.type).border}` }} />
                  <span className={r.covered ? 'text-ink' : 'italic text-ink-soft'}>{r.name}</span>
                </span>
              </td>
              <td className="py-1.5 font-mono text-[11px] text-ink-soft">{r.size_ft_in.replace(' x ', ' × ')}</td>
              <td className="py-1.5 text-right tabular-nums">{r.area_sqft.toFixed(0)}</td>
              <td className="py-1.5 text-right tabular-nums text-ink-soft">{r.pct_of_plot.toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-[10px] leading-snug text-ink-muted">
        Coverage &amp; FAR use the rule engine’s covered-area basis (open sehan, lawn and car porch excluded).
        Limits come from rules/lda_5marla.yaml. Italic rows are open to sky.
      </p>
    </div>
  );
}
