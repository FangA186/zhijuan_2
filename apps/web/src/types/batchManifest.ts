import type { CurriculumSelection } from './curriculumSelection';

export type BatchMode = 'parallel_ab' | 'unit_series' | 'mixed_groups';

export interface BatchRowCandidate {
  node_id: string;
  title: string;
  path_label: string;
}

export interface BatchRowIssue {
  code: string;
  severity: string;
  field: string;
  message: string;
  candidates?: BatchRowCandidate[];
}

export interface BatchRowDraft {
  row_id: string | null;
  group_id?: string | null;
  group_mode?: 'single' | 'parallel' | 'unit_series' | null;
  title: string;
  variant_label: string | null;
  scope_node_ids: string[];
  scope_summary: string;
  curriculum_selection?: CurriculumSelection | null;
  reference_file?: { id?: string; name: string; template_id?: string | null } | null;
  overrides: Record<string, unknown>;
  validation_issues: BatchRowIssue[];
}

export interface BatchRowView extends BatchRowDraft {
  position: number;
  derived_selection_hash: string | null;
  effective_values: Record<string, unknown>;
}

export interface BatchManifest {
  manifest_id: string;
  owner_id: string;
  mode: BatchMode;
  manifest_revision: number;
  manifest_hash: string;
  stale: boolean;
  stale_reason: string | null;
  ready_for_generation: boolean;
  blocking_issue_count: number;
  common_values: Record<string, unknown>;
  rows: BatchRowView[];
  updated_at: string;
}

export interface BatchPrefillSuggestion {
  confidence: 'high';
  mode: BatchMode;
  common_requirements: string | null;
  rows: Array<BatchRowDraft & { position: number }>;
}

export interface BatchManifestResponse {
  session_id: string;
  session_version: number;
  enabled: boolean;
  manifest: BatchManifest | null;
  prefill_suggestion: BatchPrefillSuggestion | null;
}

export interface SaveBatchManifestBody {
  target_version: number;
  expected_manifest_revision: number;
  mode: BatchMode;
  common_values: Record<string, unknown>;
  rows: Array<{
    row_id: string | null;
    group_id?: string | null;
    group_mode?: 'single' | 'parallel' | 'unit_series' | null;
    title: string;
    variant_label: string | null;
    scope_node_ids: string[];
    curriculum_selection?: CurriculumSelection | null;
    reference_file?: { id?: string; name: string; template_id?: string | null } | null;
    overrides: Record<string, unknown>;
  }>;
}
