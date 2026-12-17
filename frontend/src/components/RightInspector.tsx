import { useState } from 'react';
import { Inspector } from './editor/Inspector';
import { ViewMenu } from './editor/ViewMenu';
import { RoomPalette } from './editor/RoomPalette';
import { FurniturePalette } from './editor/FurniturePalette';
import { useStore } from '@/state/store';

type Tab = 'rooms' | 'furniture';

export function RightInspector({ live }: { live: { running: boolean; error: string | null } }) {
  const selection = useStore((s) => s.editor.selection);
  const readOnly = useStore((s) => s.ui.readOnly);
  const [tab, setTab] = useState<Tab>('rooms');
  const [viewOpen, setViewOpen] = useState(false);

  return (
    <aside className="flex h-full w-[300px] shrink-0 flex-col border-l border-line bg-white">
      {selection && (
        <section className="border-b border-line bg-brand-50/40 p-3">
          <Inspector />
        </section>
      )}

      {!readOnly && (
        <>
          <div className="flex gap-1 border-b border-line px-3 pt-3">
            {(['rooms', 'furniture'] as Tab[]).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`-mb-px rounded-t-lg border px-3 py-1.5 text-xs font-semibold capitalize transition ${
                  tab === t
                    ? 'border-line border-b-white bg-white text-brand'
                    : 'border-transparent text-ink-muted hover:text-ink'
                }`}
              >
                {t === 'rooms' ? 'Add rooms' : 'Furniture'}
              </button>
            ))}
          </div>
          <div className="min-h-0 flex-1 overflow-auto p-3">
            {tab === 'rooms' ? <RoomPalette /> : <FurniturePalette />}
            {!selection && (
              <div className="mt-4 rounded-lg border border-dashed border-line p-3 text-[11px] leading-relaxed text-ink-muted">
                <b className="text-ink-soft">Tips</b>
                <br />• Drag a room to move it; drop it on another room to swap them.
                <br />• Select a room and drag a green handle to move that wall — the room next
                door adjusts with it.
                <br />• Ctrl+Z undoes any change.
              </div>
            )}
          </div>
        </>
      )}
      {readOnly && <div className="flex-1" />}

      <div className="border-t border-line p-3">
        <button
          className="flex w-full items-center justify-between text-xs font-semibold text-ink-soft"
          onClick={() => setViewOpen((v) => !v)}
        >
          View options <span>{viewOpen ? '▾' : '▸'}</span>
        </button>
        {viewOpen && (
          <div className="mt-2">
            <ViewMenu />
          </div>
        )}
        <div className="mt-2 text-[10px] text-ink-muted">
          {live.running ? 'Checking…' : live.error ? `Check failed: ${live.error}` : 'Checks up to date.'} ·
          Pre-design aid — not an approved drawing.
        </div>
      </div>
    </aside>
  );
}
