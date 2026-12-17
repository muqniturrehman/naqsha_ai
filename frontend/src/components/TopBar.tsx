import { useState } from 'react';
import { ApiCallError, apiBase } from '@/api/client';
import { useStore } from '@/state/store';
import type { CanvasView } from '@/state/store';
import { SaveLoadMenu } from './editor/SaveLoadMenu';

export function TopBar() {
  const name = useStore((s) => s.projectName);
  const setName = useStore((s) => s.setProjectName);
  const gen = useStore((s) => s.gen);
  const undo = useStore((s) => s.undo);
  const redo = useStore((s) => s.redo);
  const canUndo = useStore((s) => s.editor.past.length > 0);
  const canRedo = useStore((s) => s.editor.future.length > 0);
  const dirty = useStore((s) => s.editor.dirty);
  const canvasView = useStore((s) => s.editor.canvasView);
  const setCanvasView = useStore((s) => s.setCanvasView);
  const plan = useStore((s) => s.plan);
  const report = useStore((s) => s.report);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function exportPdf() {
    if (!plan) return;
    setExporting(true);
    setError(null);
    try {
      // If we have a 3D canvas on screen, grab a PNG snapshot.
      let snapshot: string | null = null;
      if (canvasView !== '2d') {
        const grab = (window as unknown as { __naqshaSnapshot?: () => string | null }).__naqshaSnapshot;
        if (typeof grab === 'function') snapshot = grab();
      }

      const res = await fetch(`${apiBase}/plans/export/pdf`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          plan,
          report,
          project_name: name,
          snapshot_png_b64: snapshot,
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

  return (
    <header className="flex h-12 items-center justify-between border-b border-line bg-surface px-4">
      <div className="flex items-center gap-3">
        <span className="font-semibold tracking-tight text-brand">NaqshaAI</span>
        <span className="text-ink-muted">|</span>
        <input
          className="w-56 rounded-md bg-transparent px-2 py-1 text-sm font-medium text-ink
            hover:bg-surface-hover focus:bg-surface-hover focus:outline-none"
          value={name}
          onChange={(e) => setName(e.target.value)}
          aria-label="Project name"
        />
        {gen.running && (
          <span className="chip bg-surface-hover">
            <span className="h-2 w-2 animate-pulse rounded-full bg-brand" />
            Generating…
          </span>
        )}
        {dirty && !gen.running && (
          <span className="chip text-warn" title="You have unsaved changes">
            Unsaved changes
          </span>
        )}
      </div>

      <div className="flex items-center gap-2">
        <div className="flex overflow-hidden rounded-md border border-line" role="group">
          {(['2d', '3d', 'split'] as const).map((v) => (
            <button
              key={v}
              className={`px-2 py-1 text-xs capitalize ${
                canvasView === v
                  ? 'bg-brand-soft/60 text-brand font-medium'
                  : 'hover:bg-surface-hover'
              }`}
              onClick={() => setCanvasView(v as CanvasView)}
              title={`${v === 'split' ? '2D + 3D side by side' : v.toUpperCase() + ' view'}`}
            >
              {v}
            </button>
          ))}
        </div>

        <button className="btn" disabled={!canUndo} onClick={undo} title="Undo (Ctrl+Z)">
          Undo
        </button>
        <button className="btn" disabled={!canRedo} onClick={redo} title="Redo (Ctrl+Y)">
          Redo
        </button>
        <SaveLoadMenu />
        <button
          className="btn"
          disabled={!plan || exporting}
          onClick={exportPdf}
          title="Export plan + compliance report as a PDF"
        >
          {exporting ? 'Exporting…' : 'Export PDF'}
        </button>
        {error && (
          <span className="chip text-fail" title={error}>
            Export failed
          </span>
        )}
      </div>
    </header>
  );
}
