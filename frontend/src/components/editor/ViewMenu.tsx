import { useStore } from '@/state/store';

export function ViewMenu() {
  const view = useStore((s) => s.editor.view);
  const setView = useStore((s) => s.setView);
  const snap = useStore((s) => s.editor.snapEnabled);
  const setSnap = useStore((s) => s.setSnap);

  const toggles: Array<{ key: keyof typeof view; label: string }> = [
    { key: 'grid', label: 'Grid' },
    { key: 'dimensions', label: 'Dimensions' },
    { key: 'labels', label: 'Room labels' },
    { key: 'setbacks', label: 'Setback zones' },
    { key: 'furniture', label: 'Furniture' },
  ];

  return (
    <div className="space-y-1 text-xs">
      <div className="label">View</div>
      {toggles.map((t) => (
        <label key={t.key} className="toggle">
          <input
            type="checkbox"
            checked={view[t.key]}
            onChange={(e) => setView(t.key, e.target.checked)}
          />
          {t.label}
          {t.key === 'furniture' && <span className="text-ink-muted">(Phase 8)</span>}
        </label>
      ))}
      <label className="toggle">
        <input type="checkbox" checked={snap} onChange={(e) => setSnap(e.target.checked)} />
        Snap (6″ grid + neighbours)
      </label>
    </div>
  );
}
