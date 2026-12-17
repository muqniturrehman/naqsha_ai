import { useEffect, useRef, useState } from 'react';
import { ApiCallError, api } from '@/api/client';
import { subscribeJob } from '@/api/sse';
import { useStore } from '@/state/store';
import { Sparkline } from './Sparkline';
import type { JobResultResponse, LoopLogEntry } from '@/types/api';

export function GenProgress() {
  const gen = useStore((s) => s.gen);
  const brief = useStore((s) => s.brief);
  const plot = useStore((s) => s.plot);
  const startGen = useStore((s) => s.startGen);
  const appendLog = useStore((s) => s.appendLog);
  const finishGen = useStore((s) => s.finishGen);
  const failGen = useStore((s) => s.failGen);
  const resetGen = useStore((s) => s.resetGen);
  const setPlan = useStore((s) => s.setPlan);
  const [launching, setLaunching] = useState(false);
  const cancelRef = useRef<(() => void) | null>(null);

  // Clean up SSE subscription on unmount.
  useEffect(
    () => () => {
      cancelRef.current?.();
    },
    [],
  );

  async function onGenerate() {
    setLaunching(true);
    resetGen();
    try {
      const job = await api.generate(brief, plot);
      startGen(job.job_id);
      cancelRef.current?.();
      cancelRef.current = subscribeJob(job.job_id, {
        onRound: (data) => appendLog(data as LoopLogEntry),
        onDone: async () => {
          try {
            const final = (await api.job(job.job_id)) as JobResultResponse;
            finishGen({
              plan: final.plan,
              report: final.report,
              score: final.score,
              rounds: final.rounds,
              duration_s: final.duration_s,
              all_hard_passed: final.all_hard_passed,
              used_fallback: final.used_fallback,
            });
            setPlan(final.plan ?? null, final.report ?? null);
          } catch (e) {
            failGen(e instanceof Error ? e.message : String(e));
          }
        },
        onError: (err) => {
          failGen(err instanceof Error ? err.message : 'SSE error');
        },
      });
    } catch (e) {
      failGen(e instanceof ApiCallError ? e.message : String(e));
    } finally {
      setLaunching(false);
    }
  }

  function onCancel() {
    cancelRef.current?.();
    cancelRef.current = null;
    failGen('Cancelled by user');
  }

  const scoreSeries = gen.log
    .filter((e) => typeof e.score === 'number')
    .map((e) => e.score as number);

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <button
          className="btn-primary"
          onClick={onGenerate}
          disabled={gen.running || launching || plot.width_ft <= 0 || brief.bedrooms <= 0}
        >
          {gen.running ? 'Generating…' : 'Generate plan'}
        </button>
        {gen.running && (
          <button className="btn" onClick={onCancel}>
            Cancel
          </button>
        )}
        {scoreSeries.length > 0 && (
          <div className="ml-auto flex items-center gap-1 text-xs text-ink-muted">
            <span>Score</span>
            <Sparkline values={scoreSeries} />
            <span className="w-8 text-right font-medium text-ink">
              {scoreSeries[scoreSeries.length - 1].toFixed(0)}
            </span>
          </div>
        )}
      </div>

      {gen.error && (
        <div className="rounded-md border border-fail/30 bg-red-50 px-3 py-2 text-sm text-red-900">
          {gen.error}
        </div>
      )}

      {gen.log.length > 0 && (
        <div className="card max-h-56 overflow-auto p-2 text-xs">
          <ul className="space-y-1 font-mono">
            {gen.log.map((e, i) => (
              <li key={i} className="flex gap-2">
                <span className="w-12 text-ink-muted">{e.at_s.toFixed(1)}s</span>
                <span
                  className={
                    e.kind === 'error'
                      ? 'text-fail'
                      : e.kind === 'fallback'
                        ? 'text-warn'
                        : e.kind === 'stop'
                          ? 'text-pass'
                          : 'text-ink'
                  }
                >
                  {e.message}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {gen.final && !gen.running && (
        <div className="rounded-md border border-line bg-surface p-2 text-xs text-ink">
          Done in {gen.final.rounds} round{gen.final.rounds === 1 ? '' : 's'} ·{' '}
          {gen.final.duration_s.toFixed(1)}s · score{' '}
          {gen.final.score?.total ? gen.final.score.total.toFixed(1) : '—'}
          {gen.final.used_fallback && (
            <span className="ml-1 text-warn"> · library fallback</span>
          )}
        </div>
      )}
    </div>
  );
}
