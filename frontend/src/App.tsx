import { Suspense, lazy } from 'react';
import { TopBar } from './components/TopBar';
import { LeftPanel } from './components/LeftPanel';
import { PlanCanvas } from './components/PlanCanvas';
import { RightInspector } from './components/RightInspector';
import { Toasts } from './components/Toasts';
import { useKeybindings } from './hooks/useKeybindings';
import { useStore } from './state/store';

// Lazy so the (~500 KB) three.js chunk only loads when the user flips
// to 3D or Split — stays out of the 2D-only path.
const Scene3D = lazy(() =>
  import('./components/editor/Scene3D').then((m) => ({ default: m.Scene3D })),
);

export default function App() {
  useKeybindings();
  const view = useStore((s) => s.editor.canvasView);
  return (
    <div className="flex h-full flex-col">
      <TopBar />
      <div className="flex min-h-0 flex-1">
        <LeftPanel />
        <main className="flex min-w-0 flex-1 bg-surface-panel">
          {view === '2d' && <PlanCanvas />}
          {view === '3d' && (
            <Suspense fallback={<Loading label="Loading 3D view…" />}>
              <Scene3D />
            </Suspense>
          )}
          {view === 'split' && (
            <div className="grid min-w-0 flex-1 grid-cols-2 gap-px bg-line">
              <div className="min-w-0 bg-surface-panel">
                <PlanCanvas />
              </div>
              <div className="min-w-0 bg-surface-panel">
                <Suspense fallback={<Loading label="Loading 3D view…" />}>
                  <Scene3D />
                </Suspense>
              </div>
            </div>
          )}
        </main>
        <RightInspector />
      </div>
      <Toasts />
    </div>
  );
}

function Loading({ label }: { label: string }) {
  return (
    <div className="flex h-full w-full items-center justify-center text-sm text-ink-muted">
      {label}
    </div>
  );
}
