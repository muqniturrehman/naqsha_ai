import { Suspense, lazy, useEffect, useState } from 'react';
import { Loader2, Lock } from 'lucide-react';
import { api } from './api/client';
import { DesigningView } from './components/DesigningView';
import { Landing } from './components/Landing';
import { Present } from './components/Present';
import { PlanCanvas } from './components/PlanCanvas';
import { RightInspector } from './components/RightInspector';
import { Toasts } from './components/Toasts';
import { TopBar } from './components/TopBar';
import { VariantsModal } from './components/VariantsModal';
import { WorkspaceLeft } from './components/WorkspaceLeft';
import { useKeybindings } from './hooks/useKeybindings';
import { useLiveCheck } from './hooks/useLiveCheck';
import { useStore } from './state/store';
import type { Facing } from './types/api';

// Lazy so the (~500 KB) three.js chunk only loads when the user flips
// to 3D or Split — stays out of the 2D-only path.
const Scene3D = lazy(() =>
  import('./components/editor/Scene3D').then((m) => ({ default: m.Scene3D })),
);

export default function App() {
  useKeybindings();
  const running = useStore((s) => s.gen.running);
  const screen = useStore((s) => s.ui.screen);
  const planId = useStore((s) => s.plan?.meta.plan_id ?? null);
  const shareState = useSharedPlanLoader();

  // A plan that arrives while on the landing page (library pick, project
  // open) moves the user to the editor.
  useEffect(() => {
    const s = useStore.getState();
    if (planId && !s.gen.running && s.ui.screen === 'landing') s.setUi({ screen: 'workspace' });
  }, [planId]);

  let body;
  if (shareState === 'loading') body = <Centered><Loader2 className="h-5 w-5 animate-spin" /> Loading shared plan…</Centered>;
  else if (shareState === 'missing')
    body = (
      <Centered>
        <Lock className="h-5 w-5" /> This share link doesn’t exist or the plan was deleted.
      </Centered>
    );
  else if (running) body = <DesigningView />;
  else if (screen === 'landing') body = <Landing />;
  else if (screen === 'present') body = <Present />;
  else body = <Workspace />;

  return (
    <div className="flex h-full flex-col bg-paper">
      <TopBar />
      <div className="relative flex min-h-0 flex-1">{body}</div>
      <VariantsModal />
      <Toasts />
    </div>
  );
}

function Workspace() {
  const view = useStore((s) => s.editor.canvasView);
  const readOnly = useStore((s) => s.ui.readOnly);
  const live = useLiveCheck();
  return (
    <>
      <WorkspaceLeft />
      <main className="relative flex min-w-0 flex-1 bg-surface-panel">
        {view === '2d' && <PlanCanvas />}
        {view === '3d' && (
          <Suspense fallback={<Centered>Loading 3D view…</Centered>}>
            <Scene3D />
          </Suspense>
        )}
        {view === 'split' && (
          <div className="grid min-w-0 flex-1 grid-cols-2 gap-px bg-line">
            <div className="min-w-0 bg-surface-panel">
              <PlanCanvas />
            </div>
            <div className="min-w-0 bg-surface-panel">
              <Suspense fallback={<Centered>Loading 3D view…</Centered>}>
                <Scene3D />
              </Suspense>
            </div>
          </div>
        )}
        <div className="pointer-events-none absolute bottom-3 right-3 rounded-md bg-white/85 px-2 py-1 text-[10px] font-medium text-amber-700 shadow-sm">
          Pre-design aid — not an approved drawing
        </div>
      </main>
      {!readOnly && <RightInspector live={live} />}
    </>
  );
}

function Centered({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-full w-full items-center justify-center gap-2 text-sm text-ink-muted">{children}</div>
  );
}

/** `/?share=TOKEN` opens a read-only snapshot from the projects DB. */
function useSharedPlanLoader(): 'none' | 'loading' | 'ready' | 'missing' {
  const [token] = useState(() => new URLSearchParams(window.location.search).get('share'));
  const [state, setState] = useState<'none' | 'loading' | 'ready' | 'missing'>(token ? 'loading' : 'none');
  useEffect(() => {
    if (!token) return;
    api
      .getShare(token)
      .then((sh) => {
        const s = useStore.getState();
        s.setPlot({
          width_ft: sh.plan.plot.width_ft,
          depth_ft: sh.plan.plot.depth_ft,
          facing: sh.plan.plot.facing as Facing,
        });
        s.setPlan(sh.plan, sh.report);
        s.setProjectName(sh.project_name);
        if (sh.brief_text) s.setBriefText(sh.brief_text);
        s.setUi({ readOnly: true, shareToken: token, screen: 'workspace', leftTab: 'checks' });
        api
          .checkPlan(sh.plan)
          .then((r) => r.score && useStore.getState().setUi({ liveScore: r.score }))
          .catch(() => undefined);
        setState('ready');
      })
      .catch(() => setState('missing'));
  }, [token]);
  return state;
}
