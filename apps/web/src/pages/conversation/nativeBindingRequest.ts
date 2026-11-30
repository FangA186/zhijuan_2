import type { WorkbenchSnapshot } from '../../types/conversation';

export type NativeAction = 'bind' | 'resume';
type NativeApi = {
  getWorkbenchSession(id: string): Promise<WorkbenchSnapshot>;
  startNativeBinding(id: string, version: number, key: string): Promise<WorkbenchSnapshot>;
  resumeGenerationFromPlan(id: string, version: number, planId: string, planHash: string,
    mode: 'native' | 'reference', key: string): Promise<WorkbenchSnapshot>;
};
export const nativeActionStorage = (snapshot: WorkbenchSnapshot, action: NativeAction) =>
  'zhijuan:native-action:' + snapshot.session_id + ':' + snapshot.version + ':' + action;
export function nativeActionPending(snapshot: WorkbenchSnapshot, action: NativeAction): boolean {
  try { return Boolean(window.sessionStorage.getItem(nativeActionStorage(snapshot, action))); }
  catch { return true; }
}
export function canNativeAction(snapshot: WorkbenchSnapshot, action: NativeAction, busy = false): boolean {
  if (busy || nativeActionPending(snapshot, action)) return false;
  if (['QUEUED', 'RUNNING', 'RECONCILING', 'PAUSED'].includes(snapshot.task?.status || '')) return false;
  if (['planning', 'generating', 'rendering', 'reconciling'].includes(snapshot.workflow?.stage || '')) return false;
  if (action === 'bind') return snapshot.native_binding?.eligible === true && !snapshot.native_layout;
  const plan = snapshot.plan_resume;
  return Boolean(plan?.eligible && plan.plan_job_id && /^[0-9a-f]{64}$/.test(plan.plan_hash || '') &&
    ['native', 'reference'].includes(plan.layout_mode || ''));
}
export async function performNativeAction(api: NativeApi, snapshot: WorkbenchSnapshot,
  action: NativeAction, key: string): Promise<WorkbenchSnapshot> {
  if (nativeActionPending(snapshot, action)) return api.getWorkbenchSession(snapshot.session_id);
  if (!canNativeAction(snapshot, action)) return api.getWorkbenchSession(snapshot.session_id);
  const storage = nativeActionStorage(snapshot, action);
  window.sessionStorage.setItem(storage, key);
  try {
    if (action === 'bind') return await api.startNativeBinding(snapshot.session_id, snapshot.version, key);
    const plan = snapshot.plan_resume!;
    return await api.resumeGenerationFromPlan(snapshot.session_id, snapshot.version,
      plan.plan_job_id!, plan.plan_hash!, plan.layout_mode!, key);
  } catch (error) {
    if ([403, 409, 412, 422, 428].includes((error as { status?: number }).status || 0) &&
        window.sessionStorage.getItem(storage) === key) window.sessionStorage.removeItem(storage);
    throw error;
  }
}
