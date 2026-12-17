// Floating banner over the canvas that describes a pending AI edit.
// Accept pushes current plan onto undo and swaps to the proposal; Reject
// drops it.
import { useStore } from '@/state/store';
import { ftToFtIn, sqFt } from '@/lib/format';

export function PendingEditBanner() {
  const pending = useStore((s) => s.nl.pending);
  const accept = useStore((s) => s.nlAcceptPending);
  const reject = useStore((s) => s.nlRejectPending);

  if (!pending) return null;

  const { diff, instruction, report } = pending;

  const changedCount =
    diff.added_ids.length + diff.removed_ids.length + diff.modified_ids.length;

  const beforeFails = report.legal_summary.failed;

  return (
    <div className="pointer-events-auto absolute left-1/2 top-3 z-20 w-[min(92%,640px)] -translate-x-1/2 rounded-md border border-brand bg-surface shadow-lg">
      <div className="flex items-start gap-3 p-3">
        <div className="flex-1 space-y-1">
          <div className="flex items-center gap-2 text-sm font-medium text-brand">
            <span className="inline-block h-2 w-2 rounded-full bg-brand" />
            AI edit ready
          </div>
          <div className="text-xs text-ink">
            <span className="font-medium">You asked:</span> “{instruction}”
          </div>
          <div className="text-xs text-ink-soft">
            {changedCount === 0
              ? 'No changes — the assistant did not alter the plan.'
              : `${diff.modified_ids.length} room${diff.modified_ids.length === 1 ? '' : 's'} modified, ` +
                `${diff.added_ids.length} added, ${diff.removed_ids.length} removed.`}
            {' · '}
            Legal issues after:{' '}
            <span className={beforeFails === 0 ? 'text-pass font-medium' : 'text-fail font-medium'}>
              {beforeFails}
            </span>
          </div>
          <details className="text-xs text-ink-muted">
            <summary className="cursor-pointer select-none">Show changes</summary>
            <ul className="mt-1 max-h-32 space-y-0.5 overflow-auto">
              {diff.rooms
                .filter((r) => r.change !== 'unchanged')
                .map((r) => {
                  if (r.change === 'added') {
                    return (
                      <li key={r.id}>
                        <span className="text-pass">+</span> {r.after?.name} ({r.after?.type}){' '}
                        {r.after && (
                          <span className="text-ink-muted">
                            {ftToFtIn(r.after.x2 - r.after.x1)} × {ftToFtIn(r.after.y2 - r.after.y1)}
                          </span>
                        )}
                      </li>
                    );
                  }
                  if (r.change === 'removed') {
                    return (
                      <li key={r.id}>
                        <span className="text-fail">−</span> {r.before?.name}
                      </li>
                    );
                  }
                  if (!r.before || !r.after) return null;
                  const bw = r.before.x2 - r.before.x1;
                  const bh = r.before.y2 - r.before.y1;
                  const aw = r.after.x2 - r.after.x1;
                  const ah = r.after.y2 - r.after.y1;
                  return (
                    <li key={r.id}>
                      <span className="text-brand">~</span> {r.after.name}:{' '}
                      <span className="text-ink-muted">
                        {ftToFtIn(bw)}×{ftToFtIn(bh)} ({sqFt(bw * bh)}) →{' '}
                        {ftToFtIn(aw)}×{ftToFtIn(ah)} ({sqFt(aw * ah)})
                      </span>
                    </li>
                  );
                })}
            </ul>
          </details>
        </div>
        <div className="flex flex-col gap-1.5">
          <button className="btn btn-primary" onClick={accept} disabled={changedCount === 0}>
            Accept
          </button>
          <button className="btn" onClick={reject}>
            Reject
          </button>
        </div>
      </div>
    </div>
  );
}
