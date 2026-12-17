// Types for the pre-demo endpoints (estimate, variants, share).
// Mirrors backend/app/estimate/*.py, app/ai/variants.py, app/api/routers/share.py.
import type { ComplianceReport } from './api';
import type { Plan } from './plan';

export interface ScheduleRow {
  room_id: string;
  name: string;
  type: string;
  floor: number;
  width_ft: number;
  depth_ft: number;
  size_ft_in: string;
  area_sqft: number;
  pct_of_plot: number;
  covered: boolean;
}

export interface RuleLimit {
  rule_id: string;
  limit: number;
  provisional: boolean;
  clause?: string | null;
}

export interface AreaSchedule {
  rows: ScheduleRow[];
  plot_area_sqft: number;
  plot_marla: number;
  total_room_area_sqft: number;
  covered_area_sqft: number;
  total_covered_sqft: number;
  coverage_pct: number;
  far: number;
  coverage_limit?: RuleLimit | null;
  far_limit?: RuleLimit | null;
}

export interface MaterialLine {
  key: string;
  label: string;
  unit: string;
  qty: number;
  unit_price: number;
  cost: number;
}

export interface TierOption {
  key: 'economy' | 'standard' | 'premium';
  label: string;
  rate_per_sqft: number;
  note: string;
}

export interface CostEstimate {
  currency: string;
  as_of: string;
  city: string;
  tier: string;
  tiers: TierOption[];
  costed_area_sqft: number;
  rate_per_sqft: number;
  rate_is_custom: boolean;
  total: number;
  materials: MaterialLine[];
  materials_total: number;
  labour_per_sqft: number;
  labour_total: number;
  grey_structure_total: number;
  finishing_and_services: number;
  disclaimer: string;
}

export interface EstimateResponse {
  schedule: AreaSchedule;
  cost: CostEstimate;
}

export interface Variant {
  key: string;
  label: string;
  source: string;
  plan: Plan;
  report: ComplianceReport;
  score: Record<string, number>;
  covered_area_sqft: number;
  coverage_pct: number;
  room_count: number;
  cost_standard_pkr: number;
  legal_fails: number;
  advice_fails: number;
}

export interface ShareCreated {
  token: string;
  project_id: number;
  version: number;
  path: string;
}

export interface SharedPlan {
  token: string;
  project_name: string;
  version: number;
  shared_at: string;
  brief_text?: string | null;
  plan: Plan;
  report: ComplianceReport;
  schedule: AreaSchedule;
  read_only: boolean;
}
