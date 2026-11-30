import type { CurriculumSelection } from './curriculumSelection';

export type PaperListMode = 'single' | 'parallel' | 'unit_series';

export interface PaperListUnitSummary {
  node_id: string;
  title: string;
}

export interface PaperListReferenceFile {
  id?: string;
  name: string;
  template_id?: string | null;
}

export interface PaperListDraft {
  mode: PaperListMode;
  paper_count: number;
  curriculum_selection?: CurriculumSelection | null;
  unit_node_ids?: string[];
  reference_file?: PaperListReferenceFile | null;
  attachments?: Array<{ id?: string; name: string }>;
  prompt_text?: string;
}

export interface PaperListGroupPayload {
  mode: PaperListMode;
  paper_count?: number | null;
  title?: string | null;
  material_id?: string | null;
  whole_book?: boolean;
  reset_form?: boolean;
  curriculum_selection?: CurriculumSelection | null;
  unit_node_ids?: string[];
  unit_summaries?: PaperListUnitSummary[];
  reference_file?: PaperListReferenceFile | null;
  attachments?: Array<{ id?: string; name: string }>;
  prompt_text?: string;
  group_settings?: Record<string, unknown>;
}

export interface PaperListGroup {
  group_id: string;
  owner_id: string;
  position: number;
  mode: PaperListMode;
  paper_count: number;
  title: string;
  curriculum_selection: CurriculumSelection | null;
  unit_node_ids: string[];
  unit_summaries: PaperListUnitSummary[];
  reference_file: PaperListReferenceFile | null;
  attachments: Array<{ id?: string; name: string }>;
  prompt_text: string;
  group_settings: Record<string, unknown>;
  updated_at: string;
}

export interface PaperListResponse {
  session_id: string;
  max_papers: number;
  total_papers: number;
  remaining_papers: number;
  groups: PaperListGroup[];
  draft_form: PaperListDraft | null;
}
