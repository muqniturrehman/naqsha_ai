import type { Brief, Facing, Plot } from '@/types/api';
import { useStore } from '@/state/store';

const FACINGS: Facing[] = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];

type ToggleKey = keyof Pick<
  Brief,
  | 'needs_drawing_room'
  | 'needs_tv_lounge'
  | 'needs_dining'
  | 'needs_car_porch'
  | 'needs_servant_quarter'
  | 'needs_store'
  | 'needs_lawn'
  | 'needs_sehan'
  | 'needs_prayer_room'
>;

const TOGGLES: { key: ToggleKey; label: string }[] = [
  { key: 'needs_drawing_room', label: 'Drawing room' },
  { key: 'needs_tv_lounge', label: 'TV lounge' },
  { key: 'needs_dining', label: 'Dining' },
  { key: 'needs_car_porch', label: 'Car porch' },
  { key: 'needs_servant_quarter', label: 'Servant quarter' },
  { key: 'needs_store', label: 'Store' },
  { key: 'needs_lawn', label: 'Lawn' },
  { key: 'needs_sehan', label: 'Sehan' },
  { key: 'needs_prayer_room', label: 'Prayer room' },
];

export function BriefForm() {
  const brief = useStore((s) => s.brief);
  const setBrief = useStore((s) => s.setBrief);
  const plot = useStore((s) => s.plot);
  const setPlot = useStore((s) => s.setPlot);
  const missing = useStore((s) => s.missingFields);
  const isMissing = (k: string) => missing.includes(k);

  const presetFiveMarla = plot.width_ft === 25 && plot.depth_ft === 45;

  return (
    <div className="space-y-4">
      <section className="space-y-2">
        <div className="label">Plot</div>
        <div className="flex items-center gap-2">
          <button
            className={presetFiveMarla ? 'btn-primary' : 'btn'}
            onClick={() => setPlot({ width_ft: 25, depth_ft: 45 })}
            title="5 marla preset"
          >
            5 marla (25×45)
          </button>
          <div className="flex items-center gap-1">
            <input
              className="input w-16 text-right"
              type="number"
              value={plot.width_ft}
              onChange={(e) => setPlot({ width_ft: Number(e.target.value) })}
              min={10}
              max={120}
              aria-label="Plot width in feet"
            />
            <span className="text-xs text-ink-muted">ft wide</span>
            <span className="text-ink-muted px-1">×</span>
            <input
              className="input w-16 text-right"
              type="number"
              value={plot.depth_ft}
              onChange={(e) => setPlot({ depth_ft: Number(e.target.value) })}
              min={10}
              max={160}
              aria-label="Plot depth in feet"
            />
            <span className="text-xs text-ink-muted">ft deep</span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="label">Facing</span>
          <div className="flex gap-1">
            {FACINGS.map((f) => (
              <button
                key={f}
                className={plot.facing === f ? 'btn-primary' : 'btn'}
                onClick={() => setPlot({ facing: f })}
              >
                {f}
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="grid grid-cols-3 gap-3">
        <Field label="Bedrooms" missing={isMissing('bedrooms')}>
          <input
            className="input"
            type="number"
            min={1}
            max={6}
            value={brief.bedrooms}
            onChange={(e) => setBrief({ bedrooms: Number(e.target.value) })}
          />
        </Field>
        <Field label="Bathrooms">
          <input
            className="input"
            type="number"
            min={1}
            max={6}
            value={brief.bathrooms}
            onChange={(e) => setBrief({ bathrooms: Number(e.target.value) })}
          />
        </Field>
        <Field label="Attached baths">
          <input
            className="input"
            type="number"
            min={0}
            max={6}
            value={brief.attached_baths}
            onChange={(e) => setBrief({ attached_baths: Number(e.target.value) })}
          />
        </Field>
      </section>

      <section className="grid grid-cols-2 gap-2">
        {TOGGLES.map((t) => (
          <label key={t.key} className="toggle">
            <input
              type="checkbox"
              checked={brief[t.key]}
              onChange={(e) => setBrief({ [t.key]: e.target.checked } as Partial<Brief>)}
            />
            {t.label}
          </label>
        ))}
      </section>

      <section>
        <div className="label mb-1">Kitchen</div>
        <div className="flex gap-1">
          {(['closed', 'open'] as const).map((k) => (
            <button
              key={k}
              className={brief.kitchen_type === k ? 'btn-primary' : 'btn'}
              onClick={() => setBrief({ kitchen_type: k })}
            >
              {k[0].toUpperCase() + k.slice(1)}
            </button>
          ))}
        </div>
      </section>

      {missing.length > 0 && (
        <div className="rounded-md border border-warn/30 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Please confirm: {missing.join(', ')}
        </div>
      )}
    </div>
  );
}

function Field({
  label,
  missing,
  children,
}: {
  label: string;
  missing?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div>
      <div className={`label mb-1 ${missing ? 'text-fail' : ''}`}>
        {label}
        {missing && ' *'}
      </div>
      <div className={missing ? 'ring-2 ring-fail/40 rounded-md' : ''}>{children}</div>
    </div>
  );
}

export function plotAndBriefAreReady(plot: Plot, brief: Brief) {
  return plot.width_ft > 0 && plot.depth_ft > 0 && brief.bedrooms > 0;
}
