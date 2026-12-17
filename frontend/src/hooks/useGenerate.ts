// One generate flow for every entry point (landing hero, demo cards, left
// panel). Steps: parse the free text -> pick up facing -> POST /plans/generate
// -> stream rounds over SSE -> load the plan -> switch to the workspace.
// The "AI is designing" view stays up for a short minimum so a cached demo
// answer (which returns instantly) still shows the pipeline stages.
import { useCallback } from 'react';
import { ApiCallError, api } from '@/api/client';
import { subscribeJob } from '@/api/sse';
import { detectFacing } from '@/lib/facing';
import { useStore } from '@/state/store';
import { useVariants } from '@/state/variants';
import type { Facing, JobResultResponse, LoopLogEntry } from '@/types/api';

export const MIN_DESIGN_MS = 3200;
let cancelCurrent: (() => void) | null = null;

export function cancelGenerate() {
  cancelCurrent?.();
  cancelCurrent = null;
  useStore.getState().failGen('Cancelled');
}

export function useGenerate() {
  return useCallback(async (opts?: { text?: string; facing?: Facing }) => {
    const st = useStore.getState();
    const text = (opts?.text ?? st.briefText).trim();
    st.resetGen();
    useVariants.getState().set({ items: null, error: null, busy: false });
    const started = performance.now();

    try {
      if (text) {
        st.setBriefText(text);
        st.setParsing(true);
        try {
          const res = await api.parseBrief(text);
          const { raw_text: _ignore, ...toMerge } = res.brief;
          void _ignore;
          st.setBrief(toMerge);
          st.setMissingFields(res.missing_fields);
        } finally {
          st.setParsing(false);
        }
      }
      const facing = opts?.facing ?? (text ? detectFacing(text) : null);
      if (facing) st.setPlot({ facing });

      const { brief, plot } = useStore.getState();
      // raw_text must travel with the brief: the demo cache matches on it.
      const fullBrief = { ...brief, raw_text: text || brief.raw_text || '' };
      const job = await api.generate(fullBrief, plot);
      st.startGen(job.job_id);

      await new Promise<void>((resolve, reject) => {
        cancelCurrent = subscribeJob(job.job_id, {
          onRound: (d) => useStore.getState().appendLog(d as LoopLogEntry),
          onDone: async () => {
            try {
              const final = (await api.job(job.job_id)) as JobResultResponse;
              const wait = MIN_DESIGN_MS - (performance.now() - started);
              if (wait > 0) await new Promise((r) => setTimeout(r, wait));
              if (!useStore.getState().gen.running) return resolve(); // cancelled
              const s = useStore.getState();
              s.finishGen({
                plan: final.plan,
                report: final.report,
                score: final.score,
                rounds: final.rounds,
                duration_s: final.duration_s,
                all_hard_passed: final.all_hard_passed,
                used_fallback: final.used_fallback,
              });
              s.setPlan(final.plan ?? null, final.report ?? null);
              s.setUi({
                screen: 'workspace',
                leftTab: 'checks',
                liveScore: final.score ?? null,
              });
              resolve();
              if (final.plan) prefetchVariants();
            } catch (e) {
              reject(e);
            }
          },
          onError: (err) => reject(err instanceof Error ? err : new Error('Connection lost')),
        });
      });
    } catch (e) {
      const msg = e instanceof ApiCallError ? e.message : e instanceof Error ? e.message : String(e);
      useStore.getState().failGen(msg);
      useStore.getState().pushToast({ kind: 'error', title: 'Generation failed', message: msg });
    } finally {
      cancelCurrent = null;
    }
  }, []);
}

export async function prefetchVariants() {
  const { brief, plot, plan, briefText } = useStore.getState();
  const v = useVariants.getState();
  if (v.busy) return;
  v.set({ busy: true, error: null });
  try {
    const res = await api.variants({ ...brief, raw_text: briefText }, plot, plan);
    useVariants.getState().set({ items: res.variants, busy: false });
  } catch (e) {
    useVariants.getState().set({
      busy: false,
      error: e instanceof Error ? e.message : String(e),
    });
  }
}
