export type PresentationStatus =
  | 'QUEUED'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'RECONCILING';

export interface PresentationCapabilities {
  skill: string;
  installed: boolean;
  version: string;
  commit: string;
  engine: string;
  profile: string;
  inputs: string[];
  output: string;
}

export interface PresentationArtifact {
  sha256: string;
  size: number;
}

export interface PresentationJob {
  job_id: string;
  status: PresentationStatus;
  created_at: string;
  updated_at: string;
  skill_commit: string;
  error_code?: string;
  artifact?: PresentationArtifact;
  download_url?: string;
}

export type PresentationMaterialRole = 'reference' | 'requirements' | 'template';

export interface PresentationMaterialRef {
  id: string;
  role: PresentationMaterialRole;
}

export interface PresentationMaterial {
  id: string;
  name: string;
  size: number;
  format: string;
  slides: number | null;
}

export interface PresentationCreateRequest {
  materials?: PresentationMaterialRef[];
  topic: string;
  source_text: string;
  slide_count: number;
  authorize_model: true;
}

export interface DownloadedPresentation {
  blob: Blob;
  filename: string;
  contentType: string;
}

export interface PresentationFormValues {
  topic: string;
  sourceText: string;
  slideCount: string;
}

export interface PresentationFieldErrors {
  topic?: string;
  source_text?: string;
  slide_count?: string;
}

export interface PendingPresentationSubmission {
  idempotencyKey: string;
  payload: PresentationCreateRequest;
  createdAt: string;
}

export interface ActivePresentationMeta {
  jobId: string;
  topic: string;
  slideCount: number;
  lastStatus?: PresentationStatus;
}

export interface PersistedPresentationSession {
  version: 1;
  activeJob?: ActivePresentationMeta;
  pendingSubmission?: PendingPresentationSubmission;
}
