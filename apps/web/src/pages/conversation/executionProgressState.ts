import type { WorkbenchSnapshot } from '../../types/conversation';

export function executionWorking(snapshot: WorkbenchSnapshot | null, busy: boolean) {
  if (busy) return true; // A local API request, not evidence of model execution.
  if (snapshot?.execution_runtime?.ready === false) return false;
  const status = snapshot?.task?.status;
  if (status && ['FAILED', 'CANCELLED', 'PARTIAL_FAILED', 'PAUSED', 'RECONCILING'].includes(status)) return false;
  return Boolean(status && ['RUNNING', 'QUEUED'].includes(status)
    || snapshot?.workflow?.stage === 'rendering' && status === 'COMPLETED');
}
