import { requestJson } from './http';
import { uid } from './config';
import type { DraftPaper, SessionSummary, WorkbenchSnapshot } from './types';

export function checkHealth(): Promise<{ status?: string; generation?: { configured?: boolean } }> {
  return requestJson('/health', { timeout: 4000 });
}

export function listSessions(): Promise<{ items: SessionSummary[] }> {
  return requestJson('/workbench/sessions');
}

export function createSession(): Promise<WorkbenchSnapshot> {
  return requestJson('/workbench/sessions', {
    method: 'POST',
    headers: { 'Idempotency-Key': uid('sess') },
  });
}

export function getSession(sessionId: string): Promise<WorkbenchSnapshot> {
  return requestJson(`/workbench/sessions/${encodeURIComponent(sessionId)}`);
}

export function uploadSessionFiles(
  sessionId: string,
  version: number,
  files: Array<{ filename: string; content_base64: string }>,
  text = '',
): Promise<WorkbenchSnapshot> {
  return requestJson(`/workbench/sessions/${encodeURIComponent(sessionId)}/uploads`, {
    method: 'POST',
    headers: { 'Idempotency-Key': uid('up') },
    data: { target_version: version, files, text },
    timeout: 60000,
  });
}

export function saveRequirements(
  sessionId: string,
  version: number,
  text: string,
  referencedFileIds: string[] = [],
): Promise<WorkbenchSnapshot> {
  return requestJson(`/workbench/sessions/${encodeURIComponent(sessionId)}/preparation/requirements`, {
    method: 'POST',
    headers: { 'Idempotency-Key': uid('req') },
    data: { target_version: version, text, referenced_file_ids: referencedFileIds },
  });
}

export function saveExamSettings(
  sessionId: string,
  version: number,
  values: Record<string, unknown>,
): Promise<DraftPaper> {
  return requestJson(`/workbench/sessions/${encodeURIComponent(sessionId)}/preparation/settings`, {
    method: 'POST',
    headers: { 'Idempotency-Key': uid('set') },
    data: { target_version: version, values },
  });
}

export function startPreparedGenerate(
  sessionId: string,
  version: number,
  setupId: string,
): Promise<DraftPaper & { job_id?: string }> {
  return requestJson(`/workbench/sessions/${encodeURIComponent(sessionId)}/preparation/generate`, {
    method: 'POST',
    headers: { 'Idempotency-Key': uid('gen') },
    data: { target_version: version, setup_id: setupId, authorize_model: true },
  });
}

export function getDraftPaper(sessionId: string): Promise<DraftPaper> {
  return requestJson(`/workbench/sessions/${encodeURIComponent(sessionId)}/paper`);
}

export function sendPaperOperation(
  sessionId: string,
  version: number,
  baseContentRev: number,
  targetNodeIds: string[],
  instruction: string,
): Promise<DraftPaper & { operation_id?: string }> {
  const opId = uid('op');
  return requestJson(`/workbench/sessions/${encodeURIComponent(sessionId)}/paper-operations`, {
    method: 'POST',
    headers: { 'Idempotency-Key': opId },
    data: {
      target_version: version,
      operation_id: opId,
      base_content_revision: baseContentRev,
      base_scoring_revision: 0,
      target_node_ids: targetNodeIds,
      intent: 'MODIFY',
      instruction,
      authorize_model: true,
    },
  });
}
