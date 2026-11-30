import type { WorkbenchSnapshot } from '../../types/conversation';

export function canRetryFailedGeneration(snapshot: WorkbenchSnapshot | null, busy = false, pending = false): boolean {
  const retry = snapshot?.generation_retry;
  const mode = snapshot?.workflow?.generation_mode || snapshot?.spec?.generation_mode;
  return Boolean(!busy && !pending && retry?.eligible === true && Number.isInteger(retry.job_version) && retry.job_version > 0 &&
    snapshot?.task?.status === 'PARTIAL_FAILED' && snapshot.task.id === retry.generation_job_id &&
    snapshot.workflow?.generation_job_id === retry.generation_job_id &&
    mode === 'student_only' &&
    !['planning', 'generating', 'rendering'].includes(snapshot.workflow?.stage || ''));
}

export function FailedGenerationRetryAction({ snapshot, busy, pending, onRetry }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; pending?: boolean; onRetry: () => void;
}) {
  const retry = snapshot?.generation_retry;
  if (!retry?.eligible || snapshot?.task?.status !== 'PARTIAL_FAILED' ||
      snapshot.task.id !== retry.generation_job_id || snapshot.workflow?.generation_job_id !== retry.generation_job_id) return null;
  const allowed = canRetryFailedGeneration(snapshot, busy, pending);
  return <div className="shrink-0 border-b border-zinc-200 bg-amber-50 px-4 py-3 text-xs">
    <p>已完成题将保留，仅重试失败题；会新建模型调用，可能再次计费，旧运行及费用记录保留。</p>
    <button type="button" disabled={!allowed} onClick={() => { if (allowed) onRetry(); }}
      className="mt-2 rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">重试失败题</button>
    {!allowed && <p role="status" className="mt-2">{pending
      ? '请求已发送，提交结果待核对。请刷新读取状态；不会自动重发。'
      : busy ? '请求处理中，请稍候。' : retry.reason || '当前状态不允许重试失败题。'}</p>}
  </div>;
}
