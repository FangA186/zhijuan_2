import type { BatchMode } from './batchManifest';

export interface BatchRunItem {
  item_id: string;
  row_id: string;
  position: number;
  title: string;
  variant_label: string | null;
  child_session_id: string;
  scope_summary: string;
  status: 'PENDING' | 'QUEUED' | 'RUNNING' | 'RECONCILING' | 'COMPLETED' | 'FAILED' | 'PAUSED_BUDGET' | 'CANCELLED';
  current_job_id: string | null;
  attempt_count: number;
  content_revision: number;
  has_content: boolean;
  confirmed: boolean;
  settled_tokens: number;
  reserved_tokens: number;
  last_error: string | null;
  actions: string[];
  updated_at: string;
}

export interface BatchRun {
  run_id: string;
  manifest_id: string;
  source_session_id: string;
  owner_id: string;
  mode: BatchMode;
  manifest_revision: number;
  confirmation_nonce: string;
  manifest_hash: string;
  status: 'QUEUED' | 'BLUEPRINTING' | 'RUNNING' | 'PAUSED_BUDGET' | 'RECONCILING' | 'COMPLETED' | 'PARTIAL_FAILED' | 'FAILED' | 'CANCELLED';
  title: string;
  blueprint: {
    status: string;
    job_id: string | null;
    error: string | null;
    frozen: boolean;
    blueprint_hash: string | null;
  };
  budget: {
    limit_tokens: number;
    settled_tokens: number;
    reserved_tokens: number;
    remaining_tokens: number;
  };
  counts: {
    total: number;
    drafted: number;
    finalized: number;
    completed: number;
    failed: number;
    reconciling: number;
  };
  cancel_requested: boolean;
  can_cancel_remaining: boolean;
  items: BatchRunItem[];
  created_at: string;
  updated_at: string;
}

export interface GroupedBatchEntry {
  run_id: string;
  source_session_id: string;
  title: string;
  mode: BatchMode;
  status: string;
  created_at: string;
  updated_at: string;
  items: Array<{
    item_id: string;
    position: number;
    title: string;
    variant_label: string | null;
    child_session_id: string;
    status: string;
    version: number;
    updated_at: string;
  }>;
}

export interface GroupedHistoryResponse {
  batches: GroupedBatchEntry[];
  standalone: Array<{ session_id: string; exam_id: string; title: string; version: number; updated_at: string }>;
}

export interface BatchComparisonFinding {
  code: string;
  severity: 'PASS' | 'REVIEW' | 'FAIL';
  item_id: string;
  child_session_id: string;
  paper_title: string;
  question_label: string | null;
  node_id: string | null;
  peer_paper_title?: string;
  peer_question_label?: string;
  similarity?: number;
  reason: string;
}

export interface BatchComparison {
  comparison_id: string;
  run_id: string;
  stage: 'draft' | 'scoring';
  status: 'PASS' | 'REVIEW' | 'FAIL';
  stale: boolean;
  stale_item_ids: string[];
  findings: BatchComparisonFinding[];
  summary: { compared_count: number; finding_count: number };
  created_at?: string;
}

export interface BatchDeliveryArtifact {
  artifact_id: string;
  kind: string;
  audience: 'student' | 'teacher';
  status: string;
  confirmation_id: string | null;
  byte_length: number;
  sha256: string;
}

export interface BatchDeliveryItem {
  item_id: string;
  position: number;
  title: string;
  child_session_id: string;
  status: string;
  confirmed: boolean;
  confirmation_id: string | null;
  content_revision: number | null;
  scoring_revision: number | null;
  artifacts: BatchDeliveryArtifact[];
}

export interface BatchDeliveryOverview {
  run_id: string;
  mode: BatchMode;
  items: BatchDeliveryItem[];
}

export interface BatchZipSelection {
  item_id: string;
  artifact_id: string;
  confirmation_id?: string | null;
}
