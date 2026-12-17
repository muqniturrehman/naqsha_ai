import { useState } from 'react';
import {
  Box,
  Columns2,
  FileDown,
  Layers,
  Loader2,
  Lock,
  PenSquare,
  Presentation,
  Redo2,
  Square,
  Undo2,
} from 'lucide-react';
import { ApiCallError, apiBase } from '@/api/client';
import { useStore } from '@/state/store';
import type { CanvasView } from '@/state/store';
import { useVariants } from '@/state/variants';
import { SaveLoadMenu } from './editor/SaveLoadMenu';
import { ShareButton } from './ShareDialog';

function Logo() {
  return (
    <span className="flex items-center gap-2">
      <svg viewBox="0 0 24 24" className="h-7 w-7" aria-hidden>
        <rect x="1" y="1" width="22" height="22" rx="6" fill="#0f766e" />
        <path d="M6 18V6h6v6h6v6z M12 6v6" fill="none" stroke="#ccfbf1" strokeWidth="1.6" strokeLinejoin="round" />
      </svg>
      <span className="text-[15px] font-semibold tracking-tight text-ink">
        Naqsha<span className="text-brand">AI</span>
      </span>
    </span>
  );
}

function Stepper() {
  const screen = useStore((s) => s.ui.screen);
  const running = useStore((s) => s.gen.running);
  const hasPlan = useStore((s) => s.plan != null);
  const setUi = useStore((s) => s.setUi);
  const current = running ? 1 : screen === 'present' ? 3 : screen === 'workspace' ? 2 : 0;
  const compact = screen !== 'landing' && !running;
  const steps = ['Brief', 'Generate', 'Edit', 'Present'];
  const target = ['landing', null, 'workspace', 'present'] as const;
  return (
    <ol className="hidden items-center gap-1 lg:flex" aria-label="Progress">
      {steps.map((label, i) => {
        const done = i < current;
        const on = i === current;
        const dest = target[i];
        const clickable = !running && dest !== null && dest !== screen && (i === 0 || hasPlan);
        return (
          <li key={label} className="flex items-center gap-1">
            {i > 0 && <span className={`h-px ${compact ? 'w-3' : 'w-6'} ${done || on ? 'bg-brand' : 'bg-line'}`} />}
            <button
              disabled={!clickable}
              onClick={() => dest && setUi({ screen: dest })}
              title={label}
              data-step={label}
              className={`flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-medium ${
                on ? 'bg-brand text-white' : done || clickable ? 'text-brand hover:bg-brand-50' : 'text-ink-muted'
              } disabled:cursor-default`}
            >
              <span
                className={`grid h-4 w-4 place-items-center rounded-full text-[10px] ${
                  on ? 'bg-white/25' : done ? 'bg-brand text-white' : 'bg-surface-hover'
                }`}
              >
                {i + 1}
              </span>
              {label}
            </button>
          </li>
        );
      })}
    </ol>
  );
}

export function TopBar() {
  const name = useStore((s) => s.projectName);
  const setName = useStore((s) => s.setProjectName);
  const undo = useStore((s) => s.undo);
  const redo = useStore((s) => s.redo);
  const canUndo = useStore((s) => s.editor.past.length > 0);
  const canRedo = useStore((s) => s.editor.future.length > 0);
  const dirty = useStore((s) => s.editor.dirty);
  const canvasView = useStore((s) => s.editor.canvasView);
  const setCanvasView = useStore((s) => s.setCanvasView);
  const plan = useStore((s) => s.plan);
  const report = useStore((s) => s.report);
  const screen = useStore((s) => s.ui.screen);
  const running = useStore((s) => s.gen.running);
  const readOnly = useStore((s) => s.ui.readOnly);
  const setUi = useStore((s) => s.setUi);
  const variantCount = useVariants((s) => s.items?.length ?? 0);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inWorkspace = screen === 'workspace' && !running;
  const inPresent = screen === 'present' && !running;

  async function exportPdf() {
    if (!plan) return;
    setExporting(true);
    setError(null);
    try {
      let snapshot: string | null = null;
      if (canvasView !== '2d' || inPresent) {
        const grab = (window as unknown as { __naqshaSnapshot?: () => string | null }).__naqshaSnapshot;
        if (typeof grab === 'function') snapshot = grab();
      }
      const { costTier, customRate } = useStore.getState().ui;
      const res = await fetch(`${apiBase}/plans/export/pdf`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          plan,
          report,
          project_name: name,
          snapshot_png_b64: snapshot,
          cost_tier: costTier,
          rate_per_sqft: customRate,
        }),
      });
      if (!res.ok) {
        let msg = `HTTP ${res.status}`;
        try {
          const env = (await res.json()) as { message?: string };
          if (env.message) msg = env.message;
        } catch {
          /* non-JSON */
        }
        throw new ApiCallError('export_failed', msg, res.status);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${name.replace(/\s+/g, '_') || 'plan'}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof ApiCallError ? e.message : String(e));
    } finally {
      setExporting(false);
    }
  }

  const VIEWS: { v: CanvasView; icon: typeof Square; label: string }[] = [
    { v: '2d', icon: Square, label: '2D' },
    { v: '3d', icon: Box, label: '3D' },
    { v: 'split', icon: Columns2, label: 'Split' },
  ];

  return (
    <header className="relative z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-line bg-white px-4">
      <div className="flex min-w-0 items-center gap-3">
        <button onClick={() => !readOnly && !running && setUi({ screen: 'landing' })} title="Home">
          <Logo />
        </button>
        {(inWorkspace || inPresent) && (
          <>
            <span className="h-5 w-px bg-line" />
            <label className="group flex min-w-0 items-center gap-1 rounded-md px-1.5 py-1 hover:bg-surface-hover">
              <PenSquare className="h-3.5 w-3.5 shrink-0 text-ink-muted" />
              <input
                className="w-40 min-w-0 bg-transparent text-sm font-medium text-ink focus:outline-none"
                value={name}
                readOnly={readOnly}
                onChange={(e) => setName(e.target.value)}
                aria-label="Project name"
              />
            </label>
            {readOnly ? (
              <span className="chip !border-amber-200 !bg-amber-50 !text-amber-800">
                <Lock className="h-3 w-3" /> Read-only shared plan
              </span>
            ) : (
              dirty && (
                <span className="chip !border-amber-200 !text-warn" title="You have unsaved changes">
                  Unsaved
                </span>
              )
            )}
          </>
        )}
      </div>

      {!readOnly && <Stepper />}

      <div className="flex items-center gap-1.5 whitespace-nowrap [&_.btn]:whitespace-nowrap">
        {inWorkspace && (
          <>
            <div className="flex rounded-lg bg-surface-hover p-0.5" role="group" aria-label="Canvas view">
              {VIEWS.map(({ v, icon: Icon, label }) => (
                <button
                  key={v}
                  data-view={v}
                  className={`flex items-center gap-1 rounded-md px-2 py-1 text-xs ${
                    canvasView === v ? 'bg-white font-medium text-brand shadow-sm' : 'text-ink-soft hover:text-ink'
                  }`}
                  onClick={() => setCanvasView(v)}
                >
                  <Icon className="h-3.5 w-3.5" /> {label}
                </button>
              ))}
            </div>
            {!readOnly && (
              <>
                <button className="btn !px-2" disabled={!canUndo} onClick={undo} title="Undo (Ctrl+Z)" aria-label="Undo">
                  <Undo2 className="h-4 w-4" />
                </button>
                <button className="btn !px-2" disabled={!canRedo} onClick={redo} title="Redo (Ctrl+Y)" aria-label="Redo">
                  <Redo2 className="h-4 w-4" />
                </button>
                <button className="btn" onClick={() => setUi({ variantsOpen: true })} data-testid="open-variants">
                  <Layers className="h-4 w-4" /> Variants
                  {variantCount > 0 && (
                    <span className="rounded-full bg-brand px-1.5 text-[10px] font-semibold text-white">{variantCount}</span>
                  )}
                </button>
                <SaveLoadMenu />
                <ShareButton />
              </>
            )}
            <button className="btn-primary whitespace-nowrap" disabled={!plan || exporting} onClick={exportPdf} title="Multi-page PDF: cover, plan, areas, cost, compliance">
              {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileDown className="h-4 w-4" />}
              Export PDF
            </button>
            {error && (
              <span className="chip text-fail" title={error}>
                Export failed
              </span>
            )}
          </>
        )}
        {inPresent && (
          <>
            <button className="btn" onClick={() => setUi({ screen: 'workspace' })}>
              <PenSquare className="h-4 w-4" /> Back to editor
            </button>
            {!readOnly && <ShareButton />}
            <button className="btn-primary whitespace-nowrap" disabled={!plan || exporting} onClick={exportPdf}>
              {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileDown className="h-4 w-4" />}
              Export PDF
            </button>
          </>
        )}
        {inWorkspace && (
          <button
            className="btn !border-brand/30 !text-brand"
            onClick={() => setUi({ screen: 'present' })}
            data-testid="open-present"
            title="Full-screen showcase of this design"
          >
            <Presentation className="h-4 w-4" /> Present
          </button>
        )}
        {screen === 'landing' && !running && <SaveLoadMenu />}
      </div>
    </header>
  );
}
