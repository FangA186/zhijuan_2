import type {
  PersistedPresentationSession,
  PresentationFormValues,
} from '../../types/presentation';
import { DEFAULT_SLIDE_COUNT } from './presentationState';

export const PRESENTATION_SESSION_STORAGE_KEY = 'zhijuan_presentation_session_v1';

export function initialFormFromSession(
  session: PersistedPresentationSession | null,
): PresentationFormValues {
  return {
    topic: session?.pendingSubmission?.payload.topic || session?.activeJob?.topic || '',
    sourceText: session?.pendingSubmission?.payload.source_text || '',
    slideCount: String(
      session?.pendingSubmission?.payload.slide_count
      ?? session?.activeJob?.slideCount
      ?? DEFAULT_SLIDE_COUNT,
    ),
  };
}

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export function loadPresentationSession(
  storage?: StorageLike | null,
): PersistedPresentationSession | null {
  if (!storage) return null;
  try {
    const raw = storage.getItem(PRESENTATION_SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PersistedPresentationSession>;
    if (parsed.version !== 1) return null;
    const session: PersistedPresentationSession = { version: 1 };
    if (parsed.activeJob && typeof parsed.activeJob.jobId === 'string' && parsed.activeJob.jobId.trim()) {
      session.activeJob = {
        jobId: parsed.activeJob.jobId,
        topic: typeof parsed.activeJob.topic === 'string' ? parsed.activeJob.topic : '',
        slideCount: typeof parsed.activeJob.slideCount === 'number' ? parsed.activeJob.slideCount : 8,
        lastStatus: parsed.activeJob.lastStatus,
      };
    }
    const pending = parsed.pendingSubmission;
    if (
      pending &&
      typeof pending.idempotencyKey === 'string' &&
      pending.idempotencyKey.trim() &&
      pending.payload &&
      typeof pending.payload.topic === 'string' &&
      typeof pending.payload.source_text === 'string' &&
      typeof pending.payload.slide_count === 'number' &&
      pending.payload.authorize_model === true
    ) {
      if (pending.payload.materials !== undefined && (!Array.isArray(pending.payload.materials) ||
        pending.payload.materials.some(r => !r || typeof r.id !== 'string' || !['reference','requirements','template'].includes(r.role)))) {
        return session.activeJob ? session : null;
      }
      session.pendingSubmission = {
        idempotencyKey: pending.idempotencyKey,
        payload: {
          topic: pending.payload.topic,
          source_text: pending.payload.source_text,
          slide_count: pending.payload.slide_count,
          authorize_model: true,
          ...(pending.payload.materials?.length ? { materials: pending.payload.materials } : {}),
        },
        createdAt: typeof pending.createdAt === 'string' ? pending.createdAt : '',
      };
    }
    return session.activeJob || session.pendingSubmission ? session : null;
  } catch {
    return null;
  }
}

export function savePresentationSession(
  storage: StorageLike | null | undefined,
  session: PersistedPresentationSession | null,
): void {
  if (!storage) return;
  try {
    if (!session || (!session.activeJob && !session.pendingSubmission)) {
      storage.removeItem(PRESENTATION_SESSION_STORAGE_KEY);
      return;
    }
    storage.setItem(PRESENTATION_SESSION_STORAGE_KEY, JSON.stringify(session));
  } catch {
    // Ignore storage quota or privacy-mode errors; in-memory state stays intact.
  }
}
