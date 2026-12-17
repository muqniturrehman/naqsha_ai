// Typed fetch wrapper. Every call unwraps our {error_code, message} envelope
// and throws an `ApiError` on non-2xx so React components can render it.
import type {
  ApiError,
  Brief,
  ComplianceReport,
  ExplainFindingResponse,
  Finding,
  JobResultResponse,
  JobStatusResponse,
  LibraryItem,
  NaturalEditResponse,
  ParseBriefResponse,
  Plot,
  SuggestFixesResponse,
} from '@/types/api';
import type { Plan } from '@/types/plan';
import type {
  EstimateResponse,
  ShareCreated,
  SharedPlan,
  Variant,
} from '@/types/extra';

const BASE = '/api';

export class ApiCallError extends Error {
  constructor(
    public code: string,
    message: string,
    public status: number,
    public details?: Record<string, unknown>,
  ) {
    super(message);
  }
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      'content-type': 'application/json',
      ...(init.headers || {}),
    },
  });
  if (!res.ok) {
    let envelope: ApiError | undefined;
    try {
      envelope = (await res.json()) as ApiError;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiCallError(
      envelope?.error_code ?? 'http_error',
      envelope?.message ?? `HTTP ${res.status}`,
      res.status,
      envelope?.details,
    );
  }
  return (await res.json()) as T;
}

// ----- endpoints -----

export const api = {
  health: () =>
    call<{
      status: string;
      llm_mode: 'real' | 'mock';
      llm_model: string;
      library_size: number;
    }>('/health'),

  parseBrief: (text: string) =>
    call<ParseBriefResponse>('/briefs/parse', {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),

  checkPlan: (plan: Plan) =>
    call<{ report: ComplianceReport; score?: Record<string, number> | null }>('/plans/check', {
      method: 'POST',
      body: JSON.stringify({ plan }),
    }),

  regenerateWalls: (plan: Plan, placeOpenings = true) =>
    call<{ plan: Plan }>('/plans/regenerate-walls', {
      method: 'POST',
      body: JSON.stringify({ plan, place_openings: placeOpenings }),
    }),

  generate: (brief: Brief, plot: Plot, maxRounds = 10, threshold = 80) =>
    call<JobStatusResponse>('/plans/generate', {
      method: 'POST',
      body: JSON.stringify({
        brief,
        plot,
        max_rounds: maxRounds,
        score_threshold: threshold,
      }),
    }),

  job: (id: string) => call<JobResultResponse>(`/jobs/${id}`),

  library: () => call<LibraryItem[]>('/library'),

  libraryPlan: (id: string) =>
    call<{ id: string; name: string; plan: Plan }>(`/library/${id}`),

  nlEdit: (plan: Plan, instruction: string, report: ComplianceReport | null) =>
    call<NaturalEditResponse>('/plans/nl-edit', {
      method: 'POST',
      body: JSON.stringify({ plan, instruction, report }),
    }),

  explainFinding: (finding: Finding, language: 'en' | 'ur' | 'roman-ur' = 'en') =>
    call<ExplainFindingResponse>('/plans/explain-finding', {
      method: 'POST',
      body: JSON.stringify({ finding, language }),
    }),

  suggestFixes: (plan: Plan, finding: Finding) =>
    call<SuggestFixesResponse>('/plans/suggest-fixes', {
      method: 'POST',
      body: JSON.stringify({ plan, finding }),
    }),

  // ----- pre-demo endpoints -----
  estimate: (plan: Plan, tier: string, ratePerSqft: number | null) =>
    call<EstimateResponse>('/plans/estimate', {
      method: 'POST',
      body: JSON.stringify({ plan, tier, rate_per_sqft: ratePerSqft }),
    }),

  variants: (brief: Brief, plot: Plot, basePlan: Plan | null) =>
    call<{ variants: Variant[] }>('/plans/variants', {
      method: 'POST',
      body: JSON.stringify({ brief, plot, base_plan: basePlan }),
    }),

  createProject: (name: string, plan: Plan, briefText?: string) =>
    call<{ id: number; name: string; latest_version: number }>('/projects', {
      method: 'POST',
      body: JSON.stringify({ name, plan, brief_text: briefText || null }),
    }),

  updateProject: (id: number, body: { name?: string; plan?: Plan }) =>
    call<{ id: number; name: string; latest_version: number }>(`/projects/${id}`, {
      method: 'PUT',
      body: JSON.stringify(body),
    }),

  share: (projectId: number) =>
    call<ShareCreated>(`/projects/${projectId}/share`, { method: 'POST' }),

  getShare: (token: string) => call<SharedPlan>(`/share/${encodeURIComponent(token)}`),
};

export const apiBase = BASE;
