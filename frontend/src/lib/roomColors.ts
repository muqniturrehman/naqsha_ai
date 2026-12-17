// Fill colours per RoomType. Kept muted so labels stay readable.
export const ROOM_COLORS: Record<string, { fill: string; border: string }> = {
  bedroom:         { fill: '#fde68a', border: '#ca8a04' },
  master_bedroom:  { fill: '#fcd34d', border: '#b45309' },
  bathroom:        { fill: '#bae6fd', border: '#0369a1' },
  attached_bath:   { fill: '#bfdbfe', border: '#1e40af' },
  kitchen:         { fill: '#fecaca', border: '#b91c1c' },
  drawing_room:    { fill: '#ddd6fe', border: '#6d28d9' },
  dining:          { fill: '#e9d5ff', border: '#7c3aed' },
  tv_lounge:       { fill: '#fbcfe8', border: '#be185d' },
  car_porch:       { fill: '#e5e7eb', border: '#4b5563' },
  lawn:            { fill: '#bbf7d0', border: '#15803d' },
  store:           { fill: '#e7e5e4', border: '#57534e' },
  servant_quarter: { fill: '#fed7aa', border: '#c2410c' },
  stair:           { fill: '#f1f5f9', border: '#475569' },
  lobby:           { fill: '#ecfeff', border: '#0e7490' },
  laundry:         { fill: '#e0f2fe', border: '#0369a1' },
  open_courtyard:  { fill: '#d9f99d', border: '#4d7c0f' },
  prayer_room:     { fill: '#fef3c7', border: '#92400e' },
  other:           { fill: '#f3f4f6', border: '#6b7280' },
};

export function roomColor(type: string) {
  return ROOM_COLORS[type] ?? ROOM_COLORS.other;
}
