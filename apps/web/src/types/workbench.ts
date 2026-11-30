import { GenerationRuntimeState } from './job';

export type AppView = 'setup' | 'paper' | 'history' | 'review' | 'debug' | 'project';
export type PaperSubView = 'progress' | 'edit' | 'preview';

export type UserRole = 'teacher' | 'reviewer' | 'admin';

export interface ServiceStatusDetail {
  state: GenerationRuntimeState | null;
  checking: boolean;
  onRecheck: () => void;
}
