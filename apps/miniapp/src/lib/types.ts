export interface SessionSummary {
  session_id: string;
  exam_id: string;
  title: string;
  version: number;
  updated_at: string;
}

export interface WorkbenchFile {
  id: string;
  kind: 'original' | 'blank' | 'generated' | 'layout_preview';
  name: string;
  version: number | null;
  audience?: 'student' | 'teacher_listening';
  status: 'PENDING' | 'READY' | 'FAILED' | 'STALE';
  media_type: string;
  download_url?: string | null;
}

export interface WorkbenchTask {
  id: string;
  status: string;
  stage: string;
  progress?: number | null;
  error?: string | null;
  completed_questions?: number;
  total_questions?: number;
  feedback?: {
    message?: string;
    events?: { at: string; stage: string; message: string }[];
  } | null;
}

export interface WorkbenchSnapshot {
  session_id: string;
  exam_id: string;
  title: string;
  version: number;
  updated_at: string;
  workflow_mode?: 'legacy_scored_v1' | 'draft_first_v1';
  files: WorkbenchFile[];
  task?: WorkbenchTask | null;
  material_understanding?: {
    id: string | null;
    status: string;
    stale: boolean;
    values: Record<string, unknown>;
  } | null;
  curriculum_selection?: {
    textbooks: Array<{ id?: string; material_id?: string; title: string; subject?: string; grade?: string }>;
  } | null;
  listening_audio?: {
    status: string;
    audio_url?: string | null;
    file_id?: string | null;
    duration_seconds?: number;
  } | null;
}

export interface PaperNode {
  node_id: string;
  kind: 'section' | 'question' | 'subquestion' | 'shared_material' | 'paragraph' | 'option' | 'image' | 'answer_space';
  parent_id: string | null;
  order: number;
  number_label: string | null;
  text: string;
}

export interface DraftArtifact {
  artifact_id: string;
  kind: string;
  audience: 'student' | 'teacher';
  status: string;
  media_type: string | null;
  download_url: string | null;
}

export interface DraftPaper {
  session_id: string;
  version: number;
  setup?: {
    setup_id: string;
    values: Record<string, unknown>;
    stale?: boolean;
    generation_job_id?: string | null;
  } | null;
  content?: {
    revision: number;
    title: string;
    status: 'EMPTY' | 'PARTIAL' | 'EDITABLE_DRAFT';
    completeness_issues: string[];
    nodes: PaperNode[];
    listening?: {
      sections: Array<{ title?: string; items: Array<{ label: string }> }>;
    } | null;
  } | null;
  confirmation?: {
    confirmation_id: string;
    status: string;
  } | null;
  artifacts?: DraftArtifact[];
}

export interface PresentationJob {
  job_id: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'RECONCILING' | string;
  topic?: string;
  slide_count?: number;
  error?: string | null;
  download_url?: string | null;
}
