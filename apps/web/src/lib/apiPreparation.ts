import { ApiCurriculumSelection } from './apiCurriculumSelection';
import type { WorkbenchSnapshot } from '../types/conversation';

export class ApiPreparation extends ApiCurriculumSelection {
  public workbenchUrl(path: string): string { return `${this.baseUrl}/workbench/${path}`; }
  protected async workbenchRequest<T>(path: string, options: RequestInit = {}, timeoutMs = 15000): Promise<T> {
    return this.responseJson<T>(await fetch(this.workbenchUrl(path), {
      ...options, signal: AbortSignal.timeout(timeoutMs),
    }));
  }

  public understandPreparation(id: string, version: number, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/preparation/understanding`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, authorize_model: true }),
    });
  }

  public manualContinuePreparation(id: string, version: number, key: string, ignoredFileIds: string[] = []): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/preparation/manual-continue`, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify({ target_version: version, ignored_file_ids: ignoredFileIds }),
    });
  }

  public reconcileWorkbenchSession(id: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/interrupt/reconcile`, { method: 'POST' });
  }

  public archiveReconcilingTask(id: string, version: number, key: string): Promise<WorkbenchSnapshot> {
    return this.workbenchRequest(`sessions/${encodeURIComponent(id)}/reconciling/archive`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'If-Match': String(version), 'Idempotency-Key': key },
    });
  }
}
