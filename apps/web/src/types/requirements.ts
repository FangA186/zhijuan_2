export interface RequirementsInterpretation {
  job_id: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'CONFIRMED' | 'PAUSED' | 'RECONCILING' | 'FAILED' | 'CANCELLED';
  rounds: number;
  progress?: {
    phase: 'reading' | 'merging' | 'repairing' | 'reviewing';
    repair_attempts?: number;
    completed_blocks: number; total_blocks: number;
    created_at?: string; updated_at?: string; observed_at?: string;
  };
  can_resume?: boolean;
  previous?: { topics: string[]; excluded_topics: string[] } | null;
  error?: string;
  summary?: string;
  proposal_hash?: string;
  material?: import('./spec').TextbookSummary;
  values: Record<string, unknown>;
  included: string[];
  excluded: string[];
  questions: string[];
  requirements: { id: string; text: string; kind: string; score_x100: number | null; question_ids: string[] }[];
  adjustments: { question_id: string; kind: string | null; score_x100: number | null; reason: string }[];
}
