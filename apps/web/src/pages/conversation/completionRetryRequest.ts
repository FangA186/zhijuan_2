import type { WorkbenchSnapshot } from '../../types/conversation';
import { authorizedRetryOperation, authorizedRetryPending } from './semanticRetryRequest';

type RetryApi = {
  getWorkbenchSession(id: string): Promise<WorkbenchSnapshot>;
  retryWorkbenchCompletion(id: string, version: number, job: string, key: string): Promise<WorkbenchSnapshot>;
};
const storageKey = (snapshot: WorkbenchSnapshot) =>
  `zhijuan:completion-retry:${snapshot.session_id}:${snapshot.completion_retry?.job_id}`;

export function completionRetryPending(snapshot: WorkbenchSnapshot | null): boolean {
  return snapshot?.completion_retry ? authorizedRetryPending(storageKey(snapshot)) : false;
}

export function completionRetryOperation(api: RetryApi, snapshot: WorkbenchSnapshot) {
  return authorizedRetryOperation(storageKey(snapshot), () => api.getWorkbenchSession(snapshot.session_id),
    key => api.retryWorkbenchCompletion(snapshot.session_id, snapshot.version,
      snapshot.completion_retry!.job_id!, key));
}
