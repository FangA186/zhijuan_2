import type { WorkbenchSnapshot } from '../../types/conversation';

type RetryApi = {
  getWorkbenchSession(id: string): Promise<WorkbenchSnapshot>;
  retryWorkbenchSemantics(id: string, version: number, previous: string, key: string): Promise<WorkbenchSnapshot>;
};
const storageKey = (snapshot: WorkbenchSnapshot) =>
  `zhijuan:semantic-retry:${snapshot.session_id}:${snapshot.semantic_retry?.previous_job_id}`;

export function semanticRetryPending(snapshot: WorkbenchSnapshot | null): boolean {
  if (!snapshot?.semantic_retry) return false;
  return authorizedRetryPending(storageKey(snapshot));
}

export function authorizedRetryPending(storage: string): boolean {
  try { return Boolean(window.sessionStorage.getItem(storage)); }
  catch { return true; }
}

export function semanticRetryOperation(api: RetryApi, snapshot: WorkbenchSnapshot) {
  return authorizedRetryOperation(storageKey(snapshot), () => api.getWorkbenchSession(snapshot.session_id),
    key => api.retryWorkbenchSemantics(snapshot.session_id, snapshot.version, snapshot.semantic_retry!.previous_job_id, key));
}

export function authorizedRetryOperation(storage: string, read: () => Promise<WorkbenchSnapshot>,
  post: (key: string) => Promise<WorkbenchSnapshot>) {
  let sent = false;
  return async (key: string): Promise<WorkbenchSnapshot> => {
    // Persist before sending: an uncertain POST is followed only by GET, including after refresh.
    if (sent || authorizedRetryPending(storage)) return read();
    window.sessionStorage.setItem(storage, key);
    sent = true;
    try {
      return await post(key);
    } catch (error) {
      // Only explicit admission rejection proves no new job; transport/5xx stays uncertain.
      const status = (error as { status?: unknown })?.status;
      if (status === 409 || status === 422) {
        if (window.sessionStorage.getItem(storage) === key) {
          window.sessionStorage.removeItem(storage);
          sent = false;
        }
      }
      throw error;
    }
  };
}
