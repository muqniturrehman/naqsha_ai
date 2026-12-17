// Debounced POST /plans/estimate for the current plan + cost settings.
import { useEffect, useState } from 'react';
import { api } from '@/api/client';
import { useStore } from '@/state/store';
import type { EstimateResponse } from '@/types/extra';

export function useEstimate() {
  const plan = useStore((s) => s.plan);
  const tier = useStore((s) => s.ui.costTier);
  const rate = useStore((s) => s.ui.customRate);
  const [data, setData] = useState<EstimateResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!plan) return;
    let live = true;
    const t = window.setTimeout(async () => {
      setBusy(true);
      try {
        const r = await api.estimate(plan, tier, rate);
        if (live) {
          setData(r);
          setError(null);
        }
      } catch (e) {
        if (live) setError(e instanceof Error ? e.message : String(e));
      } finally {
        if (live) setBusy(false);
      }
    }, 250);
    return () => {
      live = false;
      window.clearTimeout(t);
    };
  }, [plan, tier, rate]);

  return { data, error, busy };
}
