import type { FrozenPaperDelivery } from './paperSetup';

export type DraftNodeKind = 'section' | 'question' | 'subquestion' | 'shared_material' | 'paragraph' | 'option' | 'image' | 'answer_space';
export interface PaperAsset { asset_id: string; sha256: string; media_type: string; alt_text: string }
export interface PaperNode {
  node_id: string; kind: DraftNodeKind; parent_id: string | null; order: number;
  number_label: string | null; text: string; asset: PaperAsset | null; source_refs: string[]; format?: Record<string, string | number | boolean | null>;
}
export type ListeningSpeaker = 'NARRATOR' | 'FEMALE' | 'MALE';
export interface ListeningTurn { speaker: ListeningSpeaker; text: string; pause_after?: number }
export interface ListeningItem { label: string; turns: ListeningTurn[]; pause_after?: number }
export interface ListeningSection {
  order: number; genre: 'sentence' | 'dialogue' | 'passage'; title?: string;
  instruction: ListeningTurn; read_count: number; items: ListeningItem[]; pause_after?: number;
}
export interface ListeningScript {
  schema_version: 1; opening?: ListeningTurn[]; sections: ListeningSection[]; closing?: ListeningTurn[];
}
export interface PaperContent {
  schema_version: 1; mode: 'draft_first_v1'; revision: number; title: string; format?: Record<string, string | number | boolean | null>;
  status: 'EMPTY' | 'PARTIAL' | 'EDITABLE_DRAFT'; completeness_issues: string[]; nodes: PaperNode[];
  listening?: ListeningScript | null;
}
export interface ScoreItem {
  item_id: string; kind: 'question' | 'independent' | 'subtotal' | 'bonus';
  owner_node_ids: string[]; points_x100: number | null; contributes_to_maximum: boolean;
  included_in_item_id: string | null; source_evidence: { source_id: string; quote: string }[];
  status: 'KNOWN' | 'UNRESOLVED';
}
export interface ScoreCalculation {
  regular_x100: number | null; bonus_x100: number | null; maximum_x100: number | null;
  unknown_item_ids: string[]; target_difference_x100?: number | null;
  subtotals?: Record<string, { declared_x100: number | null; calculated_x100: number | null; matches: boolean | null }>;
}
export interface ScoringPlan {
  revision: number; content_revision: number; status: 'UNSPECIFIED' | 'PROPOSED' | 'CUSTOMER_CONFIRMED' | 'NOT_APPLICABLE' | 'STALE';
  target_total_score_x100: number | null; source_declared_total_score_x100: number | null;
  items: ScoreItem[]; calculation?: ScoreCalculation;
  manual_scoring?: {
    target_total_score_x100: number | null;
    sections: { node_id: string; target_x100: number | null; item_ids: string[] }[];
    derived_subtotals?: Record<string, string[]>;
    issues?: string[];
  };
}
export interface EditOperation {
  op: 'replace_text' | 'insert_node' | 'delete_node' | 'replace_asset' | 'set_format' | 'set_document_format' | 'set_title' | 'move_node' | 'insert_section';
  node_id?: string; text?: string; old_text?: string; node?: PaperNode; asset?: PaperAsset;
  parent_id?: string | null; order?: number; format?: Record<string, string | number | boolean | null>;
}
export interface EditProposal {
  summary?: string; base_content_revision: number; base_scoring_revision?: number;
  target_node_ids: string[]; operations: EditOperation[]; questions?: string[];
  diff?: { op: string; node_id: string; before: unknown; after: unknown }[];
  impact?: { affected_node_ids: string[]; stale_artifacts: string[] };
  plan?: ScoringPlan;
}
export interface DraftOperation {
  operation_id: string; intent: 'ASK' | 'MODIFY' | 'SCORING';
  status: 'QUEUED' | 'RUNNING' | 'PROPOSED' | 'COMPLETED' | 'STALE' | 'FAILED' | 'RECONCILING';
  base_content_revision: number; base_scoring_revision: number;
  proposal?: EditProposal | { plan: ScoringPlan } | null;
  result?: { answer?: string; citations?: string[]; content_revision?: number; scoring_revision?: number } | null;
  updated_at: string;
}
export interface DraftReview {
  review_id: string; content_revision: number; scoring_revision: number;
  status: 'PASS' | 'FAIL' | 'REVIEW'; created_at: string;
  report: { status: string; issues: { issue_id: string; severity: string; node_ids: string[]; message: string; evidence: string; suggestion: string }[] };
}
export interface DraftConfirmation {
  confirmation_id: string; content_revision: number; scoring_revision: number | null;
  scoring_not_applicable: boolean; status: 'CONFIRMED' | 'SUPERSEDED';
  layout_version: string; created_at: string;
}
export interface DraftArtifact {
  artifact_id: string; kind: string; audience: 'student' | 'teacher';
  status: 'QUEUED' | 'BUILDING' | 'READY' | 'FAILED' | 'STALE';
  content_revision: number; scoring_revision: number | null; confirmation_id: string | null;
  media_type: string | null; byte_length: number | null; sha256: string | null;
  error: string | null; download_url: string | null;
}
export type VisualReviewStatus = 'PENDING' | 'PASS' | 'REVIEW' | 'PAUSED' | 'BLOCKED' | 'UNKNOWN' | 'RUNNING';
export interface VisualReviewIssue {
  page?: number; node_id?: string; message: string; severity?: string;
}
export interface VisualReviewUsage {
  prompt_tokens?: number; completion_tokens?: number; total_tokens?: number; runs?: number;
}
export interface VisualReview {
  status: VisualReviewStatus; applied_repair_rounds: number; issues: VisualReviewIssue[];
  candidate_sha256: string | null; content_revision: number; usage?: VisualReviewUsage;
  can_continue: boolean; blocked_reason?: string | null;
  source_pages_checked?: number[]; output_pages_checked?: number[];
}
export interface DraftLayoutState {
  selected: { strategy?: string; source_job_id?: string; layout_revision: number; binding_revision: number; content_revision: number; stale: boolean } | null;
  job: {
    teacher_confirmable?: boolean; rebuild_available?: boolean; input_current?: boolean; scoring_revision?: number; scoring_not_applicable?: boolean;
    quality?: {status: string; issues: string[]; warnings?: string[]; source_pages?: number | null; output_pages?: number | null;
      word_only?: boolean; checks_id?: string} | null;
    renderer_current?: boolean; job_id: string; status: string; error?: string | null; content_revision: number;
    word_ready?: boolean; pdf_ready?: boolean;
    format?: 'word' | 'word_pdf'; word_only?: boolean;
    header_revision?: number | null; spec_revision?: number | null;
    candidate_sha256?: string;
    previews: { format: string; url: string }[];
    visual_review?: VisualReview | null;
  } | null;
}
export interface LayoutOverrideInfo {
  layout_revision: number; content_revision: number; scoring_revision?: number;
  summary: string; updated_at: string; sha256?: string;
}
export interface DraftPaper {
  setup?: import('./draftSetup').DraftSetup | null;
  question_style_report?: {question_count?:number;target_counts?:Record<string,number>;tagged_counts?:Record<string,number>;count_matches:boolean;labels?:Record<string,string>;error?:string} | null;
  layout?: DraftLayoutState;
  layout_override?: LayoutOverrideInfo | null;
  layout_edit?: { status: string; changed: boolean; summary: string; applied_changes?: string[] } | null;
  mode: 'draft_first_v1'; spec: {paper_header?: PaperHeader; paper_delivery?: FrozenPaperDelivery; revision?: number}
    & Record<string, unknown>; content: PaperContent | null;
  scoring: ScoringPlan | null; render_manifest: { content_revision: number; renderer: string;
    nodes: { node_id: string; html: string; docx_bookmark: string; page: number | null }[] } | null;
  operations: DraftOperation[]; reviews: DraftReview[]; confirmations: DraftConfirmation[]; artifacts: DraftArtifact[];
  content_history: { revision: number; base_revision: number | null; created_at: string }[];
}
export interface PaperHeaderAuthor {
  mode?: 'source' | 'custom' | 'blank' | 'unset'; name?: string | null;
  source_sha256?: string | null; source_text?: string | null; selected_at?: string;
}
export interface PaperHeader { author?: PaperHeaderAuthor; revision?: number }
export interface DraftSummary {
  status?: string; job_id?: string; job_status?: string; content_revision?: number;
  scoring_revision?: number; operation_id?: string; operation_status?: string;
  confirmation_id?: string; error?: string;
}
