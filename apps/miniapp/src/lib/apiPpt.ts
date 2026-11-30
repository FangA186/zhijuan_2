import { requestJson } from './http';
import { uid } from './config';
import type { PresentationJob } from './types';

export function getPresentationCapabilities(): Promise<{ installed: boolean; output: string }> {
  return requestJson('/presentations/capabilities', { timeout: 5000 });
}

export function createPresentationJob(payload: {
  topic: string;
  source_text: string;
  slide_count: number;
}): Promise<PresentationJob> {
  return requestJson('/presentations/jobs', {
    method: 'POST',
    headers: { 'Idempotency-Key': uid('ppt') },
    data: {
      topic: payload.topic,
      source_text: payload.source_text,
      slide_count: payload.slide_count,
      materials: [],
      authorize_model: true,
    },
  });
}

export function getPresentationJob(jobId: string): Promise<PresentationJob> {
  return requestJson(`/presentations/jobs/${encodeURIComponent(jobId)}`);
}
