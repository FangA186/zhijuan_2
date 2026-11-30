import type { WorkbenchSnapshot } from '../../types/conversation';

export function canRetryCompletion(snapshot: WorkbenchSnapshot | null, busy = false, pending = false): boolean {
  const retry = snapshot?.completion_retry;
  return Boolean(!busy && !pending && retry?.eligible === true && retry.job_id &&
    snapshot?.task?.status === 'FAILED' && snapshot.task.id === retry.job_id);
}

/** One-click retry of a terminal, known "题型与分值补齐" failure (no form refill). */
export function CompletionRetryAction({ snapshot, busy, pending, onRetry, compact = false, showButton = true }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; pending?: boolean; onRetry: () => void;
  compact?: boolean; showButton?: boolean;
}) {
  const retry = snapshot?.completion_retry;
  if (!retry?.eligible || snapshot?.task?.status !== 'FAILED' ||
      snapshot.task.id !== retry.job_id) return null;
  const allowed = canRetryCompletion(snapshot, busy, pending);
  return <div aria-label="重新补齐题型与分值" className={compact
    ? 'text-xs leading-5 text-amber-900' : 'shrink-0 border-b border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-5'}>
    {!compact && <p className="font-medium">题型与分值补齐未完成，可一键重新补齐</p>}
    <p className={compact ? 'text-[11px]' : 'mt-1'}>沿用已确认要求与原卷结构；会新建一次模型调用，可能再次计费，旧运行与费用记录保留。上次结果未知的调用不会被重放。</p>
    {showButton && <button type="button" disabled={!allowed} onClick={() => { if (allowed) onRetry(); }}
      className={compact ? 'mt-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 text-white disabled:opacity-40'
        : 'mt-2 rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40'}>
      {pending ? '已提交，等待核对' : '重新补齐题型与分值'}
    </button>}
    {!allowed && <p role="status" className={compact ? 'mt-1 text-[11px]' : 'mt-2'}>{pending
      ? '请求已发送，提交结果待核对。请刷新读取状态；不会自动重发。'
      : busy ? '请求处理中，请稍候。' : retry.reason}</p>}
  </div>;
}
