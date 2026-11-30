import type { WorkbenchSnapshot } from '../../types/conversation';
import { authorizedRetryOperation, authorizedRetryPending } from './semanticRetryRequest';

type RetryApi = {
  getWorkbenchSession(id: string): Promise<WorkbenchSnapshot>;
  retryFailedWorkbenchGeneration(id: string, version: number, job: string, key: string): Promise<WorkbenchSnapshot>;
};
const storageKey = (snapshot: WorkbenchSnapshot) =>
  `zhijuan:failed-generation-retry:${snapshot.session_id}:${snapshot.generation_retry?.generation_job_id}:${snapshot.generation_retry?.job_version}`;

export function failedGenerationRetryPending(snapshot: WorkbenchSnapshot | null): boolean {
  return snapshot?.generation_retry ? authorizedRetryPending(storageKey(snapshot)) : false;
}

export function failedGenerationRetryOperation(api: RetryApi, snapshot: WorkbenchSnapshot) {
  return authorizedRetryOperation(storageKey(snapshot), () => api.getWorkbenchSession(snapshot.session_id),
    key => api.retryFailedWorkbenchGeneration(snapshot.session_id, snapshot.version,
      snapshot.generation_retry!.generation_job_id, key));
}
