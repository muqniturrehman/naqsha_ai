import { useEffect, useRef, useState } from 'react';
import { api } from '@/api/client';
import { useStore } from '@/state/store';
import type { Plan } from '@/types/plan';
import { registerWalls } from '@/lib/wallSig';

const DEBOUNCE_MS = 400;

/**
 * Debounced server round-trip whenever the plan changes.
 *
 * On each change we:
 *   1. POST /plans/regenerate-walls  → fresh wall + opening list
 *   2. POST /plans/check with that plan → compliance report
 *
 * The regenerated plan is written back to the store without pushing a
 * history entry (walls are derived data, not a user edit). The report
 * goes into `report` so the compliance panel + canvas outlines update.
 */
export function useLiveCheck() {
  const plan = useStore((s) => s.plan);
  const setReport = useStore((s) => s.setReport);
  const commitDerived = useLiveCheckWriteBack();
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inFlight = useRef<AbortController | null>(null);
  const timer = useRef<number | null>(null);

  const readOnly = useStore((s) => s.ui.readOnly);
  useEffect(() => {
    if (!plan || readOnly) return;
    // The write-back below replaces `plan` with derived walls/openings; that
    // must not trigger another check, or we loop every DEBOUNCE_MS forever
    // (which also rebuilt the 3D scene twice a second).
    if (plan === lastDerived.plan) return;
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => {
      inFlight.current?.abort();
      const ac = new AbortController();
      inFlight.current = ac;
      setRunning(true);
      setError(null);
      try {
        const regen = await api.regenerateWalls(plan, true);
        if (ac.signal.aborted) return;
        const check = await api.checkPlan(regen.plan);
        if (ac.signal.aborted) return;
        commitDerived(regen.plan);
        setReport(check.report);
        if (check.score) useStore.getState().setUi({ liveScore: check.score });
      } catch (e) {
        if (!ac.signal.aborted) setError(e instanceof Error ? e.message : String(e));
      } finally {
        if (!ac.signal.aborted) setRunning(false);
      }
    }, DEBOUNCE_MS);
    return () => {
      if (timer.current) window.clearTimeout(timer.current);
    };
  }, [plan, readOnly, commitDerived, setReport]);

  return { running, error };
}

// Module-level: the last plan object produced by the derived write-back.
const lastDerived: { plan: Plan | null } = { plan: null };

/** Write walls + openings back to the plan WITHOUT pushing a history entry. */
function useLiveCheckWriteBack() {
  const writeBack = useRef((plan: Plan) => {
    useStore.setState((s) => {
      const next = registerWalls(
        s.plan ? { ...s.plan, walls: plan.walls, openings: plan.openings } : plan,
        plan,
      );
      lastDerived.plan = next;
      return { plan: next };
    });
  });
  return writeBack.current;
}
