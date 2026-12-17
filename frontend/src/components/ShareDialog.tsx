// Create a read-only share link (saves the project first if needed).
import { useState } from 'react';
import { Check, Copy, Link2, Loader2, X } from 'lucide-react';
import { ApiCallError, api } from '@/api/client';
import { useStore } from '@/state/store';

export function ShareButton() {
  const plan = useStore((s) => s.plan);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  async function share() {
    const s = useStore.getState();
    if (!s.plan) return;
    setOpen(true);
    setBusy(true);
    setErr(null);
    setUrl(null);
    try {
      let id = s.editor.projectId;
      if (id == null) {
        const row = await api.createProject(s.projectName || 'Untitled 5-marla', s.plan, s.briefText);
        id = row.id;
        s.bindProject(row.id, row.name);
      } else if (s.editor.dirty) {
        await api.updateProject(id, { plan: s.plan, name: s.projectName });
      }
      s.markSaved();
      const link = await api.share(id);
      setUrl(`${window.location.origin}${link.path}`);
    } catch (e) {
      setErr(e instanceof ApiCallError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    if (!url) return;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard blocked: the field is selectable */
    }
  }

  return (
    <>
      <button className="btn" disabled={!plan} onClick={share} title="Read-only link to this version">
        <Link2 className="h-4 w-4" /> Share
      </button>
      {open && (
        <div className="fixed inset-0 z-40 flex items-start justify-center bg-ink/40 p-4 pt-24" onClick={() => setOpen(false)}>
          <div className="w-full max-w-md rounded-2xl bg-white p-5 shadow-2xl" onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Share">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold">
                <Link2 className="h-4 w-4 text-brand" /> Read-only share link
              </div>
              <button className="rounded p-1 hover:bg-surface-hover" onClick={() => setOpen(false)} aria-label="Close">
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-1 text-xs text-ink-soft">
              Anyone with the link can view this saved version (plan, 3D, scorecard, areas). They cannot edit it;
              later edits get a new link.
            </p>
            {busy && (
              <div className="mt-4 flex items-center gap-2 text-sm text-ink-muted">
                <Loader2 className="h-4 w-4 animate-spin" /> Saving and creating link…
              </div>
            )}
            {err && <div className="mt-4 text-sm text-fail">{err}</div>}
            {url && (
              <div className="mt-4 flex gap-2">
                <input className="input font-mono text-xs" readOnly value={url} onFocus={(e) => e.target.select()} data-testid="share-url" />
                <button className="btn-primary shrink-0" onClick={copy}>
                  {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
              </div>
            )}
            <p className="mt-3 text-[11px] text-ink-muted">
              Links work wherever this server is reachable (same machine/network for a local demo).
            </p>
          </div>
        </div>
      )}
    </>
  );
}
