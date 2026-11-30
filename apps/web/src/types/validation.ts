export type CheckStatus = 'PASS' | 'REVIEW' | 'FAIL';

export interface RuleCheckResult {
  rule_id: string;
  category: string;
  name: string;
  status: CheckStatus;
  execution_status?: 'COMPLETED' | 'NOT_RUN';
  detail?: string;
  evidence?: string;
  evidence_summary?: string;
}

export interface BlindSolveStep {
  step_number: number;
  description: string;
  expression?: string;
}

export interface BlindSolveReport {
  solver_role: string;
  model_id: string;
  is_same_model: boolean;
  derived_answer: string;
  selected_option_ids?: string[];
  steps: BlindSolveStep[];
  match_reference: boolean;
  notes: string;
  duration_ms: number;
}

export interface BlindEvidence extends Partial<Omit<BlindSolveReport, 'match_reference' | 'steps'>> {
  match_reference?: boolean | null;
  children?: Array<{ local_question_id: string; match_reference?: boolean | null }>;
  steps?: Array<Partial<BlindSolveStep> & { text?: string }>;
}

export interface ValidationRecord {
  local_id?: string;
  item_id?: string;
  overall_status: CheckStatus;
  generation_mode?: 'full' | 'student_only';
  answer_verification?: 'NOT_RUN';
  rule_checks: RuleCheckResult[];
  blind_solve?: BlindSolveReport;
  blind_evidence?: BlindEvidence | null;
  verified_at?: string;
  content_hash: string;
  repair_count?: number;
}

export interface AdjudicationRecord {
  item_id: string;
  decision: 'ACCEPT' | 'REJECT';
  reviewer_name: string;
  reviewer_role: string;
  reason: string;
  timestamp: string;
}
