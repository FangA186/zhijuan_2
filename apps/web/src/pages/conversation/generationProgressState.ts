import type { ConversationTask, ConversationWorkflow } from '../../types/conversation';
export function generationProgressState(workflow?: ConversationWorkflow | null, task?: ConversationTask | null) {
  const stage = workflow?.stage || task?.stage || '';
  if (stage === 'blocked') return 'blocked';
  if (stage === 'reconciling' || task?.status === 'RECONCILING') return 'reconciling';
  if (task?.status === 'PARTIAL_FAILED') return 'partial_failed';
  if (stage === 'failed' || task?.status === 'FAILED') return 'failed';
  if (workflow?.stage === 'completed') return 'completed';
  if (stage === 'rendering' && task?.status === 'COMPLETED') return 'awaiting_render';
  if (task?.status === 'PAUSED') return 'paused';
  if (task?.status === 'CANCELLED') return 'cancelled';
  if (task?.status === 'COMPLETED') return 'ready';
  if (['planning', 'generating', 'generation', 'rendering'].includes(stage)
      && (task?.status === 'RUNNING' || task?.status === 'QUEUED')) return 'active';
  return 'ready';
}
