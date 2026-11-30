import type { WorkbenchGuidance } from './workbenchGuidance';
import type { ExamSpec } from './spec';
import type { UserRole } from './workbench';
import type { QuestionPublic } from './candidate';
import type { DraftSummary } from './draftPaper';

export type TaskState = 'QUEUED' | 'RUNNING' | 'PAUSED' | 'RECONCILING' | 'COMPLETED' | 'PARTIAL_FAILED' | 'FAILED' | 'CANCELLED';
export interface TaskFeedback {
  upstream?: { retry_count: number; retry_limit: number; reason: string; http_status?: number };
  // Trusted service projection for this task only; never raw model output or reasoning.
  started_at?: string; updated_at?: string; message?: string;
  source_pages?: number; received_chars?: number; last_output_at?: string;
  section_count?: number; question_count?: number; unresolved_count?: number;
  step?: number; // 当前模型处理步数（来自 DSH step/start）
  events?: { at: string; stage: string; message: string }[];
}
export interface DebugRawEvent { event: string; raw?: unknown }
export interface ConversationTask {
  file_parser?: 'mineru-4.0.12' | 'legacy';
  version?: number;
  id: string; status: TaskState; stage: string; progress?: number | null;
  updated_at?: string | null;
  kind?: string; message_id?: string | null; created_at?: string | null; started_at?: string | null; deadline_utc?: string | null;
  error?: string | null; error_code?: string | null; run_id?: string | null;
  feedback?: TaskFeedback | null;
  failure?: { summary: string; action: string; recovery?: 'replace_source' } | null;
  completed_questions?: number; total_questions?: number;
}
export interface ConversationWorkflow {
  generation_mode?: 'full' | 'student_only';
  stage: string; summary: string; missing_fields?: string[];
  spec_revision?: number; confirmed_structure_version?: number;
  plan_id?: string; generation_job_id?: string; render_fit_report?: Record<string, unknown>;
  failure_reason?: string | null; failed_stage?: string | null;
  confirmed_template?: Record<string, unknown> | null;
}
export type FileKind = 'original' | 'blank' | 'generated' | 'layout_preview';
export interface LayoutNormalizedBox { x: number; y: number; width: number; height: number }
export interface LayoutElementCorrection {
  id: string; role: string; type: string; question_ref?: string | null; content_ref?: string | null;
  confidence?: number; bbox?: Record<string, number> | null; bbox_px?: Record<string, number> | null;
  bbox_normalized?: LayoutNormalizedBox | null; handwriting_status?: string;
  number_label_candidate?: string;
  reviewed?: { layout_version?: number; disposition?: 'include' | 'exclude'; exclude_reason?: string };
}
export interface LayoutCandidatePage {
  page?: number; page_order?: number; source_pixel_size?: number[]; physical_page_status?: string;
  physical_page_group?: string; columns?: number; paper?: string;
  physical_width_mm?: number; physical_height_mm?: number;
  physical_measurement_evidence?: string;
  page_size_pt?: { width?: number; height?: number } | null;
  source_page?: { asset_id?: string; page?: number; bbox_px?: number[] | Record<string, number>;
    candidate_preview_asset_id?: string; candidate_preview_asset_ids?: string[] };
  elements: LayoutElementCorrection[];
}
export interface LayoutCorrectionSubmission {
  page: number; page_order: number; paper: string; columns: number; physical_page_group: string; paper_evidence?: string;
  physical_width_mm?: number; physical_height_mm?: number;
  elements: { id: string; role: string; question_ref?: string; bbox_normalized?: LayoutNormalizedBox;
    handwriting_status: string; exclude_reason?: string }[];
}
export interface StructureQuestion {
  id: string; number_label: string; kind: string | null; score_x100: number | null;
  source_pages: number[]; material_group_id?: string | null;
  answer_space: { lines: number | null; height_mm: number | null };
  children: StructureQuestion[];
}
export interface TemplateStructureV1 {
  schema_version: 1; template_id: string; version: number;
  header: { title: string; total_score_x100: number | null; duration_minutes: number | null;
    student_fields: string[]; source_region: string | null };
  layout: { paper_size: string | null; columns: number | null; font_size_pt: number | null };
  sections: { id: string; title: string; score_x100: number | null; questions: StructureQuestion[] }[];
  material_groups: { id: string; question_ids: string[]; source_pages: number[] }[];
  unresolved: { field: string; reason: string }[];
}
export interface WorkbenchFile {
  source_purpose?: 'template' | 'supplementary';
  id: string; kind: FileKind; name: string; version: number | null;
  template_id?: string | null;
  session_id?: string; exam_id?: string; job_id?: string;
  audience?: 'student' | 'teacher_listening';
  current_native_draft?: boolean;
  status: 'PENDING' | 'READY' | 'FAILED' | 'STALE'; error?: string | null;
  structure_status?: 'RECEIVED' | 'PARSING' | 'RECONCILING' | 'READY' | 'FAILED';
  media_type: string; download_url?: string | null; preview_url?: string | null;
}
export interface ConversationMessage {
  original_text?: string; edited?: boolean;
  id: string; role: 'user' | 'assistant' | 'system'; text: string; created_at: string;
  file_references?: { asset_id: string; name: string; mention_name?: string; media_type: string; template_id?: string;
    session_id?: string; source_sha256?: string; source_revision?: string; source_purpose?: 'template' | 'supplementary';
    content_status?: 'PENDING_PARSE' | 'READY_TEXT' | 'PARTIAL_TEXT'; truncated?: boolean }[];
  execution?: { status: 'APPLIED' | 'REJECTED' | 'CONFLICT' | 'PENDING' | 'FAILED';
    summary: string; version: number | null; invalidated?: string[];
    export_type?: 'student_pdf' | 'teacher_pdf' | 'json'; open_session_id?: string };
  attachments?: { asset_id: string; name: string }[];
}
export interface WorkbenchSessionSummary {
  session_id: string; exam_id: string; title: string; version: number; updated_at: string;
}
export type { WorkbenchGuidance } from './workbenchGuidance';
export interface GenerationDisplay {
  completed: { number: number; slot_id: string; excerpt: string; review_required: boolean;
    question?: QuestionPublic; context?: QuestionPublic[]; public_asset_previews?: Record<string, string> }[];
  failed_numbers: number[];
  stream: { number: number; slot_id: string; repair_attempt: number; status: string;
    updated_at?: string; started_at?: string; public_chars: number; preview: string; notice: string;
    events: { at?: string; message: string }[] } | null;
}

export interface WorkbenchSnapshot extends WorkbenchSessionSummary {
  material_understanding?: { id: string | null; status: 'PENDING' | 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'PARTIAL' | 'MANUAL_OVERRIDE' | 'FAILED' | 'STALE' | 'RECONCILING' | 'CANCELLED'; stale: boolean;
    ignored_file_ids?: string[];
    values: Record<string, unknown>; field_issues: Array<{key:string;message:string;source_ids:string[]}>; source_status: Array<{source_id:string;status:string;message:string|null}>;
    error?: { code: string; message: string; retryable: boolean } | null } | null;
  answer_sheet_template?: import('./paperSetup').AnswerTemplate | null;
  mineru_outline?: { template_id: string; source_revision: string; file_parser: string; headings: string[] } | null;
  workflow_mode?: 'legacy_scored_v1' | 'draft_first_v1';
  draft_first?: DraftSummary | null;
  curriculum_selection_initialized?: boolean;
  curriculum_selection?: import('./curriculumSelection').CurriculumSelection | null;
  requirements_interpretation?: import('./requirements').RequirementsInterpretation | null;
  planning_repair?: { has_proposal?: boolean; status: string; rounds: number; issues: string[] } | null;
  debug_events?: DebugRawEvent[];
  debug_text?: string;
  debug_text_chars?: number;
  processing_stages?: Record<'structure' | 'binding' | 'confirmation' | 'upstream',
    { status: string; retained?: boolean; version?: number | null }>;
  execution_runtime?: { ready: boolean; status: string; reason_codes: string[]; message: string; checked_at?: string };
  controls?: import('./workbenchControls').WorkbenchControls;
  generation_display?: GenerationDisplay;
  generation_file_retry?: { eligible: boolean; generation_job_id: string; reason: string };
  generation_shape_repair?: { eligible: boolean; generation_job_id: string; job_version: number;
    numbers: number[]; slot_ids: string[]; reason: string };
  native_binding?: { eligible: boolean; can_retry?: boolean; job_id?: string; status?: TaskState;
    stage?: string; started_at?: string | null; updated_at?: string | null; reason?: string; error_code?: string };
  plan_resume?: { eligible: boolean; plan_job_id?: string; plan_hash?: string;
    layout_mode?: 'native' | 'reference'; reason?: string };
  spec: ExamSpec | null; structure: TemplateStructureV1 | null; messages: ConversationMessage[];
  files: WorkbenchFile[]; task: ConversationTask | null;
  workflow?: ConversationWorkflow | null;
  semantic_retry?: { eligible: boolean; previous_job_id: string; reason: string } | null;
  generation_retry?: { eligible: boolean; generation_job_id: string; job_version: number; reason: string } | null;
  listening_audio?: { status: string; job_id?: string; file_id?: string | null; media_type?: string | null;
    duration_seconds?: number | null; speech_segments?: number | null; error?: string | null; active?: boolean;
    report?: Record<string, number | null> } | null;
  completion_retry?: { eligible: boolean; job_id: string | null; error_code: string | null; reason: string } | null;
  structure_repair?: { eligible: boolean; reason: string; parent_job_id: string; attempted: boolean; repeat_authorized?: boolean } | null;
  native_layout?: { status: 'DRAFT_ONLY_READY'; publication_approved: false; semantic_review: 'REVIEW';
    render_fit: 'NOT_RUN'; generation_scope: 'student_only'; source_sha256?: string; manifest_digest?: string } | null;
  reference_layout?: {
    template_id: string; source_sha256: string; status: string; job_status: string; job_id?: string;
    version?: number; layout_hash?: string; locked_version?: number; preview_report?: Record<string, unknown>;
    preview_asset_id?: string; fit_report?: { status?: string; accepted?: boolean; overflow?: { page?: number; region_id?: string; question_id?: string; delta_pt?: number }[]; issues?: { code?: string; message?: string }[] };
    preview_scale?: string;
    preview_page_source_ids?: (string | null)[];
    issues?: { code?: string; message?: string; detail?: string }[]; question_bindings?: { question_ref: string; structure_question_id?: string; template_slot_id?: string }[];
    header_bindings?: { content_ref: string; structure_field?: string }[];
    material_group_bindings?: { content_ref: string; structure_material_group_id?: string; generation_material_group_id?: string }[];
    binding_suggestions?: Record<string, { structure_question_id: string; template_slot_id: string; source_label: string; structure_label: string }>;
    available_slots?: { id: string; label: string }[];
    available_groups?: { id: string; label: string }[];
    candidate_page_setup?: { page: number; page_order?: number; paper: string; columns: number; status: string;
      physical_page_group?: string; paper_evidence?: string; physical_width_mm?: number; physical_height_mm?: number }[];
    source_order_candidates?: { asset_id: string; upload_index: number; first_question_number_candidate?: number | null;
      confidence?: number; proposed_order: number }[];
    candidate_note?: string;
    invalidated_reason?: string;
    adaptation_attempts?: Record<string, number>;
    adaptation?: { job_id?: string; status?: string; question_refs?: string[]; changed_question_refs?: string[]; attempts?: Record<string, number>; max_attempts?: number; error?: string };
    layout?: { pages: LayoutCandidatePage[] };
    render_files?: { asset_id: string; filename: string; media_type?: string }[]; error?: string;
  } | null;
  guidance?: WorkbenchGuidance | null;
  undo: { command_id: string; available: boolean; reason?: string } | null;
  review: { status: string; reason?: string };
  capabilities: { can_message: boolean; can_upload: boolean; can_generate: boolean;
    can_review: boolean; can_export: boolean; reason?: string; generation_reason?: string };
}
export interface WorkbenchMessagePayload {
  // role is UI context only. The server derives all permissions from authenticated identity.
  message_id: string; target_version: number; text: string; role: UserRole;
  referenced_file_ids?: string[];
}

export interface ConversationFileReferences {
  referenced_file_ids?: string[];
  referenced_upload_indexes?: number[];
}

export interface ConversationUploadPurposeSelection {
  structure_upload_indexes?: number[];
}
