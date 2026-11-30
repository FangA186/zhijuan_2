import type { WorkbenchSnapshot } from '../../types/conversation';
export const active = (snapshot: WorkbenchSnapshot | null) => Boolean(
  snapshot?.guidance?.requirements_hint?.status === 'RUNNING' ||
  ['PENDING', 'QUEUED', 'RUNNING'].includes(snapshot?.material_understanding?.status || '') ||
  (snapshot?.task && ['QUEUED', 'RUNNING', 'RECONCILING'].includes(snapshot.task.status)) ||
  ['planning', 'generating', 'rendering'].includes(snapshot?.workflow?.stage || '') ||
  snapshot?.reference_layout?.status === 'PREPARING' ||
  ['QUEUED', 'RUNNING'].includes(snapshot?.reference_layout?.job_status || '') ||
  ['QUEUED', 'RUNNING', 'RECONCILING'].includes(snapshot?.reference_layout?.adaptation?.status || ''));
