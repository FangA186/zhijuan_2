import type { DurationGuidance } from './durationSources';
export interface WorkbenchGuidance extends DurationGuidance {
  stage: 'pending_upload' | 'parsing' | 'ready_for_input' | 'in_progress' | 'completed' | 'blocked';
  status_label: string;
  initial_intent: boolean;
  template_summary?: {
    template_id?: string; version?: number; title: string;
    total_score_x100?: number | null; duration_minutes?: number | null;
    source_region?: string | null; section_count: number;
    question_count: number; question_types: string[];
  } | null;
  known_values?: Record<string, unknown>;
  missing_fields: string[];
  blocking_reasons: string[];
  confirmed_summary?: Record<string, unknown> | null;
  requirements_hint?: { questions?: string[]; message?: string; status?: string; source?: string; scope?: string; requirements?: string[] } | null;
  source_completeness?: { complete: boolean; pages: number } | null;
}
