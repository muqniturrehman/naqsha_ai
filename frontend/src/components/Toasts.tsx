// Tiny toast stack. Reads the store's `toasts` array. Any API-facing
// component can push a message via useStore.getState().pushToast.
import { useEffect } from 'react';
import { useStore } from '@/state/store';

export function Toasts() {
  const toasts = useStore((s) => s.toasts);
  const dismiss = useStore((s) => s.dismissToast);

  // Auto-dismiss after 5 s.
  useEffect(() => {
    if (toasts.length === 0) return;
    const timers = toasts.map((t) => setTimeout(() => dismiss(t.id), 5000));
    return () => timers.forEach(clearTimeout);
  }, [toasts, dismiss]);

  if (toasts.length === 0) return null;
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-40 flex w-80 flex-col gap-2">
      {toasts.map((t) => (
        <div
          key={t.id}
          className={`pointer-events-auto rounded-md border px-3 py-2 text-xs shadow-lg ${
            t.kind === 'error'
              ? 'border-fail/40 bg-fail/10 text-fail'
              : t.kind === 'warn'
                ? 'border-warn/40 bg-warn/10 text-ink'
                : 'border-brand/40 bg-brand/10 text-ink'
          }`}
        >
          <div className="flex items-start gap-2">
            <div className="flex-1">
              {t.title && <div className="font-medium">{t.title}</div>}
              <div>{t.message}</div>
            </div>
            <button
              className="text-[11px] text-ink-muted hover:text-ink"
              onClick={() => dismiss(t.id)}
            >
              ×
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
