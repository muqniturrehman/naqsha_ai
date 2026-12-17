import { useLiveCheck } from '@/hooks/useLiveCheck';
import { Inspector } from './editor/Inspector';
import { ViewMenu } from './editor/ViewMenu';
import { RoomPalette } from './editor/RoomPalette';

export function RightInspector() {
  const live = useLiveCheck();

  return (
    <aside className="flex h-full w-[300px] shrink-0 flex-col gap-3 overflow-auto border-l border-line bg-surface-panel p-3">
      <section className="card p-3">
        <RoomPalette />
      </section>
      <section className="card p-3">
        <Inspector />
      </section>
      <section className="card p-3">
        <ViewMenu />
      </section>
      <div className="mt-auto text-[10px] text-ink-muted">
        {live.running ? 'Checking…' : live.error ? `Check failed: ${live.error}` : 'Up to date.'}
        <br />
        Pre-design aid — not an approved drawing.
      </div>
    </aside>
  );
}
