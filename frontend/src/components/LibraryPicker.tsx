import { useEffect, useState } from 'react';
import { ApiCallError, api } from '@/api/client';
import { useStore } from '@/state/store';
import type { LibraryItem } from '@/types/api';

export function LibraryPicker() {
  const [items, setItems] = useState<LibraryItem[] | null>(null);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const setPlan = useStore((s) => s.setPlan);
  const setPlot = useStore((s) => s.setPlot);
  const setBrief = useStore((s) => s.setBrief);

  useEffect(() => {
    api
      .library()
      .then(setItems)
      .catch((e) => setError(e instanceof ApiCallError ? e.message : String(e)));
  }, []);

  async function load(it: LibraryItem) {
    setLoadingId(it.id);
    setError(null);
    try {
      const { plan } = await api.libraryPlan(it.id);
      setPlan(plan, null);
      setPlot({
        width_ft: plan.plot.width_ft,
        depth_ft: plan.plot.depth_ft,
        facing: plan.plot.facing as LibraryItem['facing'],
      });
      if (plan.meta?.brief) {
        const { raw_text: _ignore, ...rest } = plan.meta.brief;
        setBrief(rest);
      }
      // Then run /plans/check so the panel populates.
      const { report } = await api.checkPlan(plan);
      setPlan(plan, report);
    } catch (e) {
      setError(e instanceof ApiCallError ? e.message : String(e));
    } finally {
      setLoadingId(null);
    }
  }

  if (error)
    return <div className="text-xs text-fail">Could not load library: {error}</div>;
  if (!items) return <div className="text-xs text-ink-muted">Loading library…</div>;

  return (
    <div className="space-y-1">
      <div className="label">Start from a library plan</div>
      <ul className="max-h-40 space-y-1 overflow-auto">
        {items.map((it) => (
          <li key={it.id}>
            <button
              className="w-full rounded-md border border-line bg-surface px-2 py-1
                text-left text-xs text-ink hover:bg-surface-hover"
              onClick={() => load(it)}
              disabled={loadingId === it.id}
            >
              <span className="font-medium">{it.id}</span>
              <span className="text-ink-muted"> · {it.facing} · {it.bedrooms} bed · {it.bathrooms} bath</span>
              {loadingId === it.id && <span className="ml-1 text-ink-muted">…</span>}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
