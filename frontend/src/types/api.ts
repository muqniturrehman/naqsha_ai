// Hand-written API shapes. The canonical `Plan` lives in ./plan.ts and is
// generated from docs/plan.schema.json. Anything not covered by that schema
// (requests, responses, job result envelopes) is defined here.
import type { Plan } from './plan';

export type Facing = 'N' | 'NE' | 'E' | 'SE' | 'S' | 'SW' | 'W' | 'NW';

export interface Brief {
  raw_text?: string | null;
  bedrooms: number;
  bathrooms: number;
  attached_baths: number;
  needs_drawing_room: boolean;
  needs_tv_lounge: boolean;
  needs_dining: boolean;
  needs_car_porch: boolean;
  needs_servant_quarter: boolean;
  needs_store: boolean;
  needs_lawn: boolean;
  needs_sehan: boolean;
  needs_prayer_room: boolean;
  kitchen_type: 'open' | 'closed';
  special_notes?: string | null;
  floors: number;
  extras?: Record<string, string | number | boolean>;
}

export interface Plot {
  width_ft: number;
  depth_ft: number;
  facing: Facing;
  road_sides?: ('front' | 'rear' | 'left' | 'right')[];
  society?: string | null;
  authority?: 'LDA';
}

export interface Finding {
  rule_id: string;
  rule_title: string;
  kind: 'bylaw' | 'advice';
  severity: 'error' | 'warning' | 'info';
  status: 'pass' | 'fail' | 'not_applicable';
  provisional: boolean;
  measured?: string | number | null;
  limit?: string | number | null;
  unit?: string | null;
  affected: Record<string, string[]>;
  message: string;
  fix_hint?: string | null;
  clause?: string | null;
}

export interface ReportSummary {
  total: number;
  passed: number;
  failed: number;
  not_applicable: number;
  by_severity: Record<string, number>;
  provisional_findings: number;
}

export interface ComplianceReport {
  legal: Finding[];
  recommendations: Finding[];
  legal_summary: ReportSummary;
  recommendations_summary: ReportSummary;
  is_legally_compliant: boolean;
  is_legally_compliant_including_provisional: boolean;
}

export interface ParseBriefResponse {
  brief: Brief;
  missing_fields: string[];
  raw_llm_text?: string | null;
}

export interface JobStatusResponse {
  job_id: string;
  state: 'queued' | 'running' | 'done' | 'error';
  created_at: string;
  rounds_run: number;
  message?: string | null;
}

export interface LoopLogEntry {
  round: number;
  at_s: number;
  kind: string;
  message: string;
  score?: number | null;
}

export interface JobResultResponse {
  job_id: string;
  state: 'queued' | 'running' | 'done' | 'error';
  plan?: Plan | null;
  report?: ComplianceReport | null;
  score?: Record<string, number> | null;
  rounds: number;
  duration_s: number;
  all_hard_passed: boolean;
  used_fallback: boolean;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_cost_usd: number;
  log: LoopLogEntry[];
  error?: string | null;
}

export interface LibraryItem {
  id: string;
  name: string;
  facing: Facing;
  bedrooms: number;
  bathrooms: number;
  note?: string | null;
}

export interface ApiError {
  error_code: string;
  message: string;
  details?: Record<string, unknown>;
}

// ---------- Phase 8: NL edit, explain, suggest ----------

export interface RoomDiffItem {
  id: string;
  name: string;
  change: 'added' | 'removed' | 'modified' | 'unchanged';
  before: { x1: number; y1: number; x2: number; y2: number; type: string; name: string } | null;
  after: { x1: number; y1: number; x2: number; y2: number; type: string; name: string } | null;
}

export interface PlanDiffSummary {
  rooms: RoomDiffItem[];
  added_ids: string[];
  removed_ids: string[];
  modified_ids: string[];
}

export interface NaturalEditResponse {
  status: 'edit' | 'clarify' | 'error';
  plan: Plan | null;
  diff: PlanDiffSummary | null;
  report: ComplianceReport | null;
  clarifying_question: string | null;
  error: string | null;
  tokens: { prompt: number; completion: number };
}

export interface ExplainFindingResponse {
  text: string;
  language: 'en' | 'ur' | 'roman-ur';
  tokens: { prompt: number; completion: number };
}

export interface FixSuggestion {
  label: string;
  plan: Plan;
  diff: PlanDiffSummary;
  report: ComplianceReport;
  fixes_target: boolean;
  introduces_new_legal_failure: boolean;
}

export interface SuggestFixesResponse {
  suggestions: FixSuggestion[];
  raw_proposals: number;
  tokens: { prompt: number; completion: number };
}
