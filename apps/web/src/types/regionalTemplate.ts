import type { ExamSection, QuestionKind } from './spec';

export type TemplateSlotKind = Exclude<QuestionKind, 'material_group'>;
export interface TemplateSlot {
  slot_id: string; order: number; question_type: TemplateSlotKind; score_x100: number; material_group_id: string | null;
}
export interface TemplateMaterialGroup { group_id: string; slot_ids: string[] }
export interface TemplateSection extends ExamSection { section_id?: string; order?: number; slots?: TemplateSlot[]; material_groups?: TemplateMaterialGroup[] }

export interface RegionSelection { province_code: string; city_code: string; data_version: string }
export interface ConfirmedTemplateRef {
  /** UI metadata read from the template record; omitted from the canonical wire reference. */
  source_kind?: 'upload' | 'search';
  template_id: string; template_version: number; structure_version: number; confirmation_id: string;
  target_region: RegionSelection;
  acknowledge_region_difference?: boolean; source_completeness_acknowledged?: boolean;
}
export interface Region { code: string; name: string; cities: { code: string; name: string }[] }
export interface RegionCatalog { data_version: string; provinces: Region[] }
export interface TemplateFileRef {
  asset_id: string; filename: string; media_type: string; size: number; sha256: string;
  preview_url: string; original_url: string;
}
export interface TemplateMatch { matched: string[]; mismatched: string[]; unknown?: string[]; warnings?: string[] }
export interface TemplateRecord {
  match?: TemplateMatch;
  template_id: string; template_version: number; structure_version: number; file_refs: TemplateFileRef[];
  target_region: RegionSelection; source_region?: Pick<RegionSelection, 'province_code' | 'city_code'> | null;
  source_kind?: 'upload' | 'search'; source_url?: string | null; source_title?: string | null;
  source?: { title?: string | null; url?: string | null };
  blocking_review_items?: string[];
  curriculum: TemplateCurriculum;
  purpose: string; structure: { title?: string; total_score_x100?: number; duration_minutes?: number | null; sections: TemplateSection[] };
  parse_status?: string; review_items: string[]; complete: boolean;
  page_count?: number | null;
  completeness_evidence?: {
    page_count?: number | null; declared_page_count?: number | null; missing_pages?: number[];
    page_text_coverage?: number | null; source_complete?: boolean | null; manual_check_required?: boolean;
  };
}
export interface TemplateCandidate extends TemplateRecord {
  match: TemplateMatch;
  source?: { title?: string; url?: string; name?: string };
}
export interface TemplateSearchJob {
  job_id: string; status: string; version: number;
  progress?: { searches_used?: number; search_limit?: number; reads_used?: number; read_limit?: number; candidate_count?: number; candidate_limit?: number } | null;
  candidates: TemplateCandidate[]; error?: string | null;
  tool_calls?: { usage?: Record<string, unknown> | null; kind?: string; status?: string }[];
  request?: TemplateSearchPayload;
}
export interface TemplateCurriculum {
  textbook_id?: string; textbook_title?: string; subject: string; grade: string; volume?: string;
  stage?: string; edition?: string | null; textbook_generation?: string | null;
  grade_match?: 'exact' | 'teacher_selected_unverified'; match_warnings?: string[];
}
export type TemplatePurpose = 'practice' | 'diagnosis' | 'review' | 'formal';
export type TemplateUploadPayload = {
  target_region: RegionSelection; source_region?: RegionSelection | null;
  curriculum: TemplateCurriculum; purpose: TemplatePurpose;
};
export type TemplateSearchPayload = {
  target_region: RegionSelection; curriculum: TemplateCurriculum; purpose: TemplatePurpose; prompt: string;
};
export type TemplateConfirmation = ConfirmedTemplateRef & {
  corrections_version: number; confirmed_at: string;
  acknowledge_region_difference: boolean; source_completeness_acknowledged: boolean;
};
export type TemplateCurrentSelection = TemplateConfirmation & {
  curriculum: TemplateCurriculum; purpose: TemplatePurpose;
  source_region?: { province_code: string; city_code: string } | null;
};
