import type { WorkbenchSnapshot } from '../../types/conversation';

const active = new Set(['QUEUED', 'RUNNING', 'RECONCILING']);
const failed = new Set(['FAILED', 'PARTIAL_FAILED', 'CANCELLED', 'PAUSED']);
export function isPreparationTask(snapshot: WorkbenchSnapshot): boolean {
  const task = snapshot.task;
  return !!task && (['material_understanding', 'template_parse', 'requirements_interpretation', 'workbench_message'].includes(task.kind || '')
    || ['understanding', 'preprocessing', 'parsing', 'requirements'].includes(task.stage));
}
function usablePreparationInput(snapshot: WorkbenchSnapshot, ignoredIds: string[]): boolean {
  const ignored = new Set(ignoredIds);
  const hasBooks = (snapshot.curriculum_selection?.textbooks?.length || 0) > 0;
  const hasText = snapshot.messages.some(m => m.role === 'user' && (m.text || '').trim().length > 0);
  const hasReadyFile = snapshot.files.some(f => f.kind === 'original' && f.status === 'READY' && !ignored.has(f.id));
  return hasBooks || hasText || hasReadyFile;
}
export function preparationState(snapshot: WorkbenchSnapshot, paperListTotal = 0) {
  const understanding = snapshot.material_understanding;
  if (understanding) {
    const pending = ['QUEUED', 'RUNNING', 'RECONCILING'].includes(understanding.status);
    const ready = (['COMPLETED', 'PARTIAL', 'MANUAL_OVERRIDE'].includes(understanding.status) && !understanding.stale) || (paperListTotal > 0 && !pending);
    const unsuccessful = !pending && !ready && understanding.status !== 'PENDING';
    const canSubmit = !pending && (understanding.status === 'PENDING' || unsuccessful || ready || paperListTotal > 0);
    const fileIds = new Set(snapshot.files.filter(f => f.kind === 'original').map(f => f.id));
    const unreadableFiles = (understanding.source_status || [])
      .filter(s => s.status === 'unreadable' && fileIds.has(s.source_id))
      .map(s => s.source_id);
    const canManualContinue = !pending && !ready && usablePreparationInput(snapshot, unreadableFiles);
    return { ready, canSubmit, pending, preparing: true, unsuccessful, canManualContinue, unreadableFiles,
      reason: understanding.status === 'RECONCILING' ? '上次材料理解结果待核对' : pending ? '正在理解材料，请稍候' : paperListTotal > 0 ? '' : understanding.status==='PENDING' ? '点击下一步，由AI理解材料' : understanding.stale ? '材料已变化，请重新理解' : unsuccessful ? '材料理解未完成，请重试' : '' };
  }
  const task = snapshot.task;
  const preparing = isPreparationTask(snapshot);
  const pending = !!task && active.has(task.status);
  const unsuccessful = preparing && !!task && failed.has(task.status);
  const unconfirmed = preparing && task?.status !== 'COMPLETED';
  const last = [...snapshot.messages].reverse().find(message => message.role === 'user');
  const receiptPending = last?.execution?.status === 'PENDING';
  const receiptFailed = ['FAILED', 'REJECTED', 'CONFLICT'].includes(last?.execution?.status || '');
  const hasSource = !!(snapshot.structure?.template_id || snapshot.mineru_outline?.template_id);
  const submitted = !!last || snapshot.files.some(file => file.kind === 'original');
  const guidancePending = snapshot.guidance?.stage === 'parsing'
    && !(snapshot.mineru_outline && task?.status === 'COMPLETED');
  const ready = paperListTotal > 0 || (submitted && hasSource && !pending && !unconfirmed && !receiptPending && !receiptFailed && !guidancePending);
  const reason = paperListTotal > 0 ? '' : pending ? task?.status === 'RECONCILING' ? '处理结果待核对' : '请等待材料处理完成'
    : unsuccessful ? '材料处理未完成，请先处理错误'
    : unconfirmed ? '处理结果尚未确认'
    : receiptPending ? '正在确认提交结果'
    : receiptFailed ? '要求未处理成功，请核对后重试'
    : !hasSource ? '请先提交参考卷并完成解析' : !submitted ? '请先提交命题要求' : '';
  return { ready, canSubmit: paperListTotal > 0 || (submitted && !pending && !receiptPending), pending, preparing, unsuccessful, canManualContinue: false, unreadableFiles: [] as string[], reason };
}
