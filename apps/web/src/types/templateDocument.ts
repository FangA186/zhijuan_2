export interface TemplateAnchor {
  asset_id: string | null; page: number | null; paragraph_id?: string | null; bbox?: number[] | null;
}
export interface TemplateBlock {
  id: string; type: 'text' | 'math' | 'table' | 'image' | 'source';
  origin: 'source' | 'teacher';
  text?: string; rows?: string[][]; asset_id?: string | null;
  source_anchor: TemplateAnchor | null;
  source_ids?: string[];
}
export interface TemplateQuestion {
  id: string; number_label: string; kind: string | null; score_x100: number | null;
  blocks: TemplateBlock[]; material_ids: string[]; children: TemplateQuestion[];
  options: { id: string; label: string; blocks: TemplateBlock[] }[];
}
export interface TemplateMaterial { id: string; blocks: TemplateBlock[] }
export interface TemplateSection {
  id: string; title: string; score_x100: number | null; blocks: TemplateBlock[];
  materials: TemplateMaterial[]; questions: TemplateQuestion[];
}
export interface TemplateIssue { id: string; kind: 'field' | 'unclassified_source' | 'manual_review'; node_id?: string | null; field?: string | null; reason: string; source_ids: string[] }
export interface TemplateDocument {
  schema_version: 2; template_id: string; source_kind: 'upload';
  document: { id: string; title: string; duration_minutes: number | null; total_score_x100: number | null; blocks: TemplateBlock[]; source_ids: string[] };
  sections: TemplateSection[]; assets: { id: string; filename: string; media_type: string }[];
  unresolved: TemplateIssue[];
  source_handling: { source_id: string; disposition: 'document' | 'answer' | 'unclassified' | 'excluded'; node_id?: string | null; reason?: string | null; teacher_acknowledged?: boolean }[];
}
export interface TemplateAssetDetail {
  role: 'original' | 'document_pdf' | 'page_preview' | 'embedded_image'; filename: string; media_type: string;
  source_asset_id?: string | null;
  page_urls?: { page: number; url: string; preview_asset_id: string | null }[];
}
export interface TemplateAnswerBlock { question_id: string; blocks: TemplateBlock[]; source_ids: string[] }
export interface TemplateUnclassifiedAnswer {
  source_id: string; text: string; source_anchor: TemplateAnchor; asset_id?: string | null; kind?: 'image' | 'text';
}
export interface TemplateParseJob {
  job_id: string; template_id: string; status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'CANCELLED' | 'RECONCILING';
  stage?: string; version: number; draft_version?: number; output_draft_version?: number | null;
  result_discarded?: boolean; error?: string | null; error_code?: string | null;
  proposal_available?: boolean;
  created_at?: string; updated_at?: string; planned_calls?: number; max_calls?: number;
  usage?: unknown; usage_status?: string | null; activity?: string[];
}
export interface TemplateUploadAccepted { template_id: string; parse_job_id: string; status: 'QUEUED'; source_kind: 'upload'; draft_version: number }
