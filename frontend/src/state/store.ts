// Single Zustand store for the app (brief flow, generation, and editor).
//
// We keep `brief` and `plot` as the source of truth; the free-text box lives
// in `briefText` and is reconciled with `brief` via /briefs/parse. The
// generation job is mirrored into { jobId, running, log, final }.
//
// Phase 7 additions: editor state (selection, history, dirty, view toggles,
// per-session project binding). The editor's `commit` method is the single
// write-path for user edits — every drag/resize/add/delete/rename ends in
// one `commit(plan)` call, which pushes a history snapshot and marks dirty.
import { create } from 'zustand';
import { ensureFurnished } from '@/lib/furniture';
import { registerWalls } from '@/lib/wallSig';
import type {
  Brief,
  ComplianceReport,
  Facing,
  LoopLogEntry,
  PlanDiffSummary,
  Plot,
} from '@/types/api';
import type { Plan } from '@/types/plan';


// ---------- Editor types ----------

export type SelectionKind = 'room' | 'wall' | 'opening' | 'stair' | 'furniture';

export interface Selection {
  kind: SelectionKind;
  id: string;
}

export interface ViewToggles {
  grid: boolean;
  dimensions: boolean;
  setbacks: boolean;
  labels: boolean;
  furniture: boolean;
}

export type CanvasView = '2d' | '3d' | 'split';

export interface EditorState {
  selection: Selection | null;
  past: Plan[];
  future: Plan[];
  dirty: boolean;
  projectId: number | null;
  projectName: string | null;
  view: ViewToggles;
  gridFt: number;        // 0.5 ft = 6"
  snapEnabled: boolean;
  canvasView: CanvasView;
}

const HISTORY_MAX = 50;

export interface GenState {
  jobId: string | null;
  running: boolean;
  log: LoopLogEntry[];
  final: {
    plan?: Plan | null;
    report?: ComplianceReport | null;
    score?: Record<string, number> | null;
    rounds: number;
    duration_s: number;
    all_hard_passed: boolean;
    used_fallback: boolean;
  } | null;
  error: string | null;
}

// Phase 8: a pending AI-proposed edit awaiting Accept / Reject.
export interface PendingEdit {
  instruction: string;
  beforePlan: Plan;
  afterPlan: Plan;
  diff: PlanDiffSummary;
  report: ComplianceReport;
  tokens: { prompt: number; completion: number };
  createdAt: number;
}

export interface NLLogEntry {
  at: number;
  instruction: string;
  outcome: 'accepted' | 'rejected' | 'clarify' | 'error';
  tokens: { prompt: number; completion: number };
  message?: string;
}

export interface Toast {
  id: number;
  kind: 'info' | 'warn' | 'error';
  title?: string;
  message: string;
}

// Pre-demo UI state: guided flow, left-panel tabs, read-only share view.
export type Screen = 'landing' | 'workspace' | 'present';
export type LeftTab = 'brief' | 'checks' | 'cost' | 'areas' | 'ai' | 'library';
export type CostTier = 'economy' | 'standard' | 'premium';

export interface UiState {
  screen: Screen;
  leftTab: LeftTab;
  leftCollapsed: boolean;
  readOnly: boolean;
  shareToken: string | null;
  variantsOpen: boolean;
  costTier: CostTier;
  customRate: number | null;     // PKR / sq ft override, null = tier default
  liveScore: Record<string, number> | null;
}

export interface AppState {
  ui: UiState;
  setUi: (patch: Partial<UiState>) => void;
  projectName: string;
  briefText: string;
  brief: Brief;
  missingFields: string[];
  plot: Plot;
  parsing: boolean;

  gen: GenState;

  plan: Plan | null;
  report: ComplianceReport | null;
  highlightedAffected: Record<string, string[]> | null;

  editor: EditorState;

  // Phase 10: toast stack
  toasts: Toast[];
  pushToast: (t: Omit<Toast, 'id'>) => void;
  dismissToast: (id: number) => void;

  // Phase 8: NL edit chat
  nl: {
    busy: boolean;
    error: string | null;
    clarifyingQuestion: string | null;
    log: NLLogEntry[];
    pending: PendingEdit | null;
  };

  setProjectName: (n: string) => void;
  setBriefText: (t: string) => void;
  setBrief: (patch: Partial<Brief>) => void;
  setMissingFields: (f: string[]) => void;
  setPlot: (patch: Partial<Plot>) => void;
  setParsing: (v: boolean) => void;

  startGen: (jobId: string) => void;
  appendLog: (entry: LoopLogEntry) => void;
  finishGen: (final: GenState['final']) => void;
  failGen: (err: string) => void;
  resetGen: () => void;

  setPlan: (plan: Plan | null, report: ComplianceReport | null) => void;
  highlight: (affected: Record<string, string[]> | null) => void;

  // Editor
  select: (sel: Selection | null) => void;
  commit: (plan: Plan, note?: string) => void;       // pushes history + dirty
  undo: () => void;
  redo: () => void;
  canUndo: () => boolean;
  canRedo: () => boolean;
  setView: <K extends keyof ViewToggles>(k: K, v: ViewToggles[K]) => void;
  setSnap: (on: boolean) => void;
  setCanvasView: (v: CanvasView) => void;
  bindProject: (id: number | null, name: string | null) => void;
  markSaved: () => void;
  setReport: (r: ComplianceReport | null) => void;

  // NL edit chat
  nlStart: () => void;
  nlSetError: (msg: string) => void;
  nlSetClarify: (q: string, tokens: NLLogEntry['tokens']) => void;
  nlSetPending: (pending: PendingEdit) => void;
  nlAcceptPending: () => void;
  nlRejectPending: () => void;
  nlClear: () => void;
}

export const DEFAULT_BRIEF: Brief = {
  raw_text: '',
  bedrooms: 3,
  bathrooms: 2,
  attached_baths: 1,
  needs_drawing_room: true,
  needs_tv_lounge: true,
  needs_dining: true,
  needs_car_porch: true,
  needs_servant_quarter: false,
  needs_store: true,
  needs_lawn: false,
  needs_sehan: false,
  needs_prayer_room: false,
  kitchen_type: 'closed',
  special_notes: null,
  floors: 1,
  extras: {},
};

export const DEFAULT_PLOT: Plot = {
  width_ft: 25,
  depth_ft: 45,
  facing: 'S' as Facing,
  road_sides: ['front'],
  authority: 'LDA',
};

const DEFAULT_EDITOR: EditorState = {
  selection: null,
  past: [],
  future: [],
  dirty: false,
  projectId: null,
  projectName: null,
  view: {
    grid: false,
    dimensions: true,
    setbacks: true,
    labels: true,
    furniture: true,
  },
  gridFt: 0.5,
  snapEnabled: true,
  canvasView: '2d',
};

export const DEFAULT_UI: UiState = {
  screen: 'landing',
  leftTab: 'checks',
  leftCollapsed: false,
  readOnly: false,
  shareToken: null,
  variantsOpen: false,
  costTier: 'standard',
  customRate: null,
  liveScore: null,
};

export const useStore = create<AppState>((set, get) => ({
  ui: { ...DEFAULT_UI },
  setUi: (patch) => set((s) => ({ ui: { ...s.ui, ...patch } })),
  projectName: 'Untitled 5-marla',
  briefText: '',
  brief: { ...DEFAULT_BRIEF },
  missingFields: [],
  plot: { ...DEFAULT_PLOT },
  parsing: false,

  gen: {
    jobId: null,
    running: false,
    log: [],
    final: null,
    error: null,
  },

  plan: null,
  report: null,
  highlightedAffected: null,

  editor: { ...DEFAULT_EDITOR },

  toasts: [],
  pushToast: (t) =>
    set((s) => ({
      toasts: [...s.toasts, { ...t, id: Date.now() + Math.random() }].slice(-5),
    })),
  dismissToast: (id) =>
    set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),

  nl: {
    busy: false,
    error: null,
    clarifyingQuestion: null,
    log: [],
    pending: null,
  },

  setProjectName: (n) => set({ projectName: n }),
  setBriefText: (t) => set({ briefText: t }),
  setBrief: (patch) => set((s) => ({ brief: { ...s.brief, ...patch } })),
  setMissingFields: (f) => set({ missingFields: f }),
  setPlot: (patch) => set((s) => ({ plot: { ...s.plot, ...patch } })),
  setParsing: (v) => set({ parsing: v }),

  startGen: (jobId) =>
    set({
      gen: { jobId, running: true, log: [], final: null, error: null },
    }),
  appendLog: (entry) =>
    set((s) => ({ gen: { ...s.gen, log: [...s.gen.log, entry] } })),
  finishGen: (final) =>
    set((s) => ({
      gen: { ...s.gen, running: false, final, error: null },
    })),
  failGen: (err) =>
    set((s) => ({
      gen: { ...s.gen, running: false, error: err },
    })),
  resetGen: () =>
    set({
      gen: {
        jobId: null,
        running: false,
        log: [],
        final: null,
        error: null,
      },
    }),

  setPlan: (plan, report) =>
    set((s) => ({
      // Every plan that enters the editor comes furnished (visual aid only).
      plan: plan ? registerWalls(ensureFurnished(plan)) : plan,
      report,
      highlightedAffected: null,
      editor: { ...s.editor, selection: null, past: [], future: [], dirty: false },
    })),
  highlight: (a) => set({ highlightedAffected: a }),
  setReport: (r) => set({ report: r }),

  select: (sel) => set((s) => ({ editor: { ...s.editor, selection: sel } })),

  commit: (plan) =>
    set((s) => {
      if (!s.plan) return { plan, editor: { ...s.editor, dirty: true } };
      const past = [...s.editor.past, s.plan].slice(-HISTORY_MAX);
      return {
        plan,
        editor: { ...s.editor, past, future: [], dirty: true },
      };
    }),

  undo: () =>
    set((s) => {
      if (s.editor.past.length === 0 || !s.plan) return {};
      const prev = s.editor.past[s.editor.past.length - 1]!;
      return {
        plan: prev,
        editor: {
          ...s.editor,
          past: s.editor.past.slice(0, -1),
          future: [s.plan, ...s.editor.future].slice(0, HISTORY_MAX),
          dirty: true,
          selection: null,
        },
      };
    }),

  redo: () =>
    set((s) => {
      if (s.editor.future.length === 0 || !s.plan) return {};
      const next = s.editor.future[0]!;
      return {
        plan: next,
        editor: {
          ...s.editor,
          past: [...s.editor.past, s.plan].slice(-HISTORY_MAX),
          future: s.editor.future.slice(1),
          dirty: true,
          selection: null,
        },
      };
    }),

  canUndo: () => get().editor.past.length > 0,
  canRedo: () => get().editor.future.length > 0,

  setView: (k, v) =>
    set((s) => ({ editor: { ...s.editor, view: { ...s.editor.view, [k]: v } } })),

  setSnap: (on) => set((s) => ({ editor: { ...s.editor, snapEnabled: on } })),
  setCanvasView: (v) => set((s) => ({ editor: { ...s.editor, canvasView: v } })),

  bindProject: (id, name) =>
    set((s) => ({
      editor: { ...s.editor, projectId: id, projectName: name, dirty: false },
    })),

  markSaved: () => set((s) => ({ editor: { ...s.editor, dirty: false } })),

  nlStart: () =>
    set((s) => ({
      nl: {
        ...s.nl,
        busy: true,
        error: null,
        clarifyingQuestion: null,
        pending: null,
      },
    })),

  nlSetError: (msg) =>
    set((s) => ({
      nl: {
        ...s.nl,
        busy: false,
        error: msg,
        pending: null,
        clarifyingQuestion: null,
        log: [
          ...s.nl.log,
          {
            at: Date.now(), instruction: '', outcome: 'error' as const,
            tokens: { prompt: 0, completion: 0 }, message: msg,
          },
        ].slice(-20),
      },
    })),

  nlSetClarify: (q, tokens) =>
    set((s) => ({
      nl: {
        ...s.nl,
        busy: false,
        clarifyingQuestion: q,
        pending: null,
        error: null,
        log: [
          ...s.nl.log,
          { at: Date.now(), instruction: '', outcome: 'clarify' as const, tokens, message: q },
        ].slice(-20),
      },
    })),

  nlSetPending: (pending) =>
    set((s) => ({
      nl: {
        ...s.nl,
        busy: false,
        pending,
        clarifyingQuestion: null,
        error: null,
      },
    })),

  nlAcceptPending: () =>
    set((s) => {
      if (!s.nl.pending) return {};
      const { afterPlan, report, instruction, tokens } = s.nl.pending;
      // Push current plan onto history so Undo rolls the edit back.
      const past =
        s.plan ? [...s.editor.past, s.plan].slice(-HISTORY_MAX) : s.editor.past;
      return {
        plan: afterPlan,
        report,
        editor: { ...s.editor, past, future: [], dirty: true, selection: null },
        nl: {
          ...s.nl,
          pending: null,
          log: [
            ...s.nl.log,
            { at: Date.now(), instruction, outcome: 'accepted' as const, tokens },
          ].slice(-20),
        },
      };
    }),

  nlRejectPending: () =>
    set((s) => {
      if (!s.nl.pending) return {};
      const { instruction, tokens } = s.nl.pending;
      return {
        nl: {
          ...s.nl,
          pending: null,
          log: [
            ...s.nl.log,
            { at: Date.now(), instruction, outcome: 'rejected' as const, tokens },
          ].slice(-20),
        },
      };
    }),

  nlClear: () =>
    set((s) => ({
      nl: {
        ...s.nl,
        busy: false,
        error: null,
        clarifyingQuestion: null,
        pending: null,
      },
    })),
}));
