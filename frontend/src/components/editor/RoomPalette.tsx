import type { RoomType } from '@/types/plan';
import { roomColor } from '@/lib/roomColors';

// Drag a palette chip onto the canvas to add a room of that type.
const PALETTE: RoomType[] = [
  'bedroom',
  'master_bedroom',
  'bathroom',
  'attached_bath',
  'kitchen',
  'drawing_room',
  'tv_lounge',
  'dining',
  'car_porch',
  'lawn',
  'open_courtyard',
  'lobby',
  'store',
  'prayer_room',
  'servant_quarter',
  'stair',
  'laundry',
  'other',
];

export function RoomPalette() {
  return (
    <div className="space-y-2">
      <div className="label">Add a room</div>
      <div className="flex flex-wrap gap-1">
        {PALETTE.map((t) => {
          const c = roomColor(t);
          return (
            <div
              key={t}
              draggable
              onDragStart={(e) => {
                e.dataTransfer.setData('application/x-room-type', t);
                e.dataTransfer.effectAllowed = 'copy';
              }}
              className="chip cursor-grab active:cursor-grabbing"
              style={{ background: c.fill, borderColor: c.border }}
              title={`Drag onto the plan to add a ${t.replace('_', ' ')}`}
            >
              {t.replace('_', ' ')}
            </div>
          );
        })}
      </div>
      <p className="text-[11px] text-ink-muted">
        Drag a chip onto the plan to add a room. Select rooms to resize or edit.
      </p>
    </div>
  );
}
