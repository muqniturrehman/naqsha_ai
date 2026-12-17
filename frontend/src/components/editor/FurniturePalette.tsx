import { useStore } from '@/state/store';
import { CATALOGUE, makeItem } from '@/lib/furniture';
import { getRoomRect } from '@/lib/edit';
import { FurnitureIcon } from './FurnitureIcon';

// Drag a piece onto the plan, or click it to drop it into the selected room.
export function FurniturePalette() {
  const plan = useStore((s) => s.plan);
  const selection = useStore((s) => s.editor.selection);
  const commit = useStore((s) => s.commit);
  const select = useStore((s) => s.select);
  const roomId =
    selection?.kind === 'room'
      ? selection.id
      : selection?.kind === 'furniture'
        ? (plan?.furniture ?? []).find((f) => f.id === selection.id)?.room_id
        : undefined;
  const groups = Array.from(new Set(CATALOGUE.map((c) => c.group)));

  return (
    <div className="space-y-3">
      <p className="text-[11px] leading-snug text-ink-muted">
        Drag a piece onto the plan, or select a room and click a piece to add it.
        Select a piece to rotate (R), duplicate or remove it.
      </p>
      {groups.map((g) => (
        <div key={g} className="space-y-1.5">
          <div className="label !text-[10px]">{g}</div>
          <div className="grid grid-cols-3 gap-1.5">
            {CATALOGUE.filter((c) => c.group === g).map((c) => (
              <button
                key={c.kind}
                draggable
                onDragStart={(e) => {
                  e.dataTransfer.setData('application/x-furniture-kind', c.kind);
                  e.dataTransfer.effectAllowed = 'copy';
                }}
                onClick={() => {
                  if (!plan || !roomId) return;
                  const r = getRoomRect(plan, roomId);
                  if (!r) return;
                  const item = makeItem(roomId, c.kind, r.x + r.w / 2, r.y + r.h / 2);
                  commit({ ...plan, furniture: [...(plan.furniture ?? []), item] });
                  select({ kind: 'furniture', id: item.id });
                }}
                title={roomId ? `Add to the selected room` : 'Drag onto a room'}
                className="group flex cursor-grab flex-col items-center gap-1 rounded-lg border border-line bg-white px-1 py-2 text-[10px] leading-tight text-ink-soft transition hover:border-brand hover:bg-brand-50 hover:text-brand active:cursor-grabbing"
              >
                <FurnitureIcon kind={c.kind} />
                <span className="text-center">{c.label}</span>
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
