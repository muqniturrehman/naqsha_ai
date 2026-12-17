import { useEffect, useState } from 'react';
import { ApiCallError } from '@/api/client';
import { FolderOpen, Save } from 'lucide-react';
import { useStore } from '@/state/store';

interface ProjectRow {
  id: number;
  name: string;
  updated_at: string;
  latest_version: number;
}

// We hit projects endpoints with a tiny fetch helper (the typed client only
// has the subset Phase 6 used; adding projects there is Phase 8 cleanup).
async function listProjects(): Promise<ProjectRow[]> {
  const r = await fetch('/api/projects');
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return (await r.json()) as ProjectRow[];
}

async function fetchProject(id: number) {
  const r = await fetch(`/api/projects/${id}`);
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return (await r.json()) as ProjectRow & { plan: unknown };
}

async function createProject(name: string, plan: unknown) {
  const r = await fetch('/api/projects', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ name, plan }),
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return (await r.json()) as ProjectRow & { plan: unknown };
}

async function updateProject(id: number, body: { name?: string; plan?: unknown }) {
  const r = await fetch(`/api/projects/${id}`, {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`HTTP ${r.status}`);
  return (await r.json()) as ProjectRow & { plan: unknown };
}

export function SaveLoadMenu() {
  const plan = useStore((s) => s.plan);
  const setPlan = useStore((s) => s.setPlan);
  const bindProject = useStore((s) => s.bindProject);
  const markSaved = useStore((s) => s.markSaved);
  const dirty = useStore((s) => s.editor.dirty);
  const projectId = useStore((s) => s.editor.projectId);
  const projectName = useStore((s) => s.editor.projectName);
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<ProjectRow[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    listProjects()
      .then(setRows)
      .catch((e) => setErr(e instanceof ApiCallError ? e.message : String(e)));
  }, [open]);

  async function onSave() {
    if (!plan) return;
    setBusy(true);
    setErr(null);
    try {
      let row;
      if (projectId == null) {
        // Use the name from the top bar instead of a blocking prompt().
        const name = useStore.getState().projectName || projectName || 'Untitled 5-marla';
        row = await createProject(name, plan);
      } else {
        row = await updateProject(projectId, { plan });
      }
      bindProject(row.id, row.name);
      markSaved();
    } catch (e) {
      setErr(e instanceof ApiCallError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function onLoad(row: ProjectRow) {
    setBusy(true);
    setErr(null);
    try {
      const full = await fetchProject(row.id);
      const loaded = (full.plan as import('@/types/plan').Plan) ?? null;
      if (loaded) {
        useStore.getState().setPlot({
          width_ft: loaded.plot.width_ft,
          depth_ft: loaded.plot.depth_ft,
          facing: loaded.plot.facing as import('@/types/api').Facing,
        });
      }
      setPlan(loaded, null);
      useStore.getState().setProjectName(row.name);
      bindProject(row.id, row.name);
      setOpen(false);
    } catch (e) {
      setErr(e instanceof ApiCallError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="relative flex items-center gap-2">
      {plan && (
        <button className="btn !px-2.5" disabled={busy} onClick={onSave} title={projectId == null ? 'Save as a new project' : 'Save a new version'}>
          <Save className="h-4 w-4" />
          Save
          {dirty && <span className="text-warn">•</span>}
        </button>
      )}
      <button className="btn !px-2.5" onClick={() => setOpen((v) => !v)} title="Open a saved project">
        <FolderOpen className="h-4 w-4" />
        Open
      </button>
      {open && (
        <div className="absolute right-0 top-full z-20 mt-1 w-72 rounded-md border border-line bg-surface p-2 text-xs shadow-lg">
          <div className="mb-1 flex items-center justify-between">
            <span className="label">Projects</span>
            <button onClick={() => setOpen(false)} className="text-ink-muted hover:text-ink">
              ×
            </button>
          </div>
          {err && <div className="text-fail">{err}</div>}
          {rows.length === 0 && !err && <div className="text-ink-muted">No saved projects yet.</div>}
          <ul className="max-h-64 space-y-0.5 overflow-auto">
            {rows.map((r) => (
              <li key={r.id}>
                <button
                  className="w-full rounded px-2 py-1 text-left hover:bg-surface-hover"
                  onClick={() => onLoad(r)}
                  disabled={busy}
                >
                  <div className="font-medium">{r.name}</div>
                  <div className="text-ink-muted">
                    v{r.latest_version} · {new Date(r.updated_at).toLocaleString()}
                  </div>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
