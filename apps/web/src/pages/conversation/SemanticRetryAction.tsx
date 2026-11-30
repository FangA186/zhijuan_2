import type { WorkbenchSnapshot } from '../../types/conversation';

export function canRetrySemantics(snapshot: WorkbenchSnapshot | null, busy = false, pending = false): boolean {
  const retry = snapshot?.semantic_retry;
  return Boolean(!busy && !pending && retry?.eligible === true && snapshot?.native_layout &&
    snapshot.task?.status === 'RECONCILING' && snapshot.task.id === retry.previous_job_id &&
    !['planning', 'generating', 'rendering'].includes(snapshot.workflow?.stage || ''));
}

export function SemanticRetryAction({ snapshot, busy, pending, onRetry }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; pending?: boolean; onRetry: () => void;
}) {
  if (!snapshot?.semantic_retry?.eligible || snapshot.task?.status !== 'RECONCILING' ||
      snapshot.task.id !== snapshot.semantic_retry.previous_job_id) return null;
  const allowed = canRetrySemantics(snapshot, busy, pending);
  return <div className="shrink-0 border-b border-zinc-200 bg-amber-50 px-4 py-3 text-xs">
    <p>上次任务已中断，费用仍待核对；继续会新建一次模型调用，可能再次计费，旧记录保留。</p>
    <button type="button" disabled={!allowed} onClick={() => { if (allowed) onRetry(); }}
      className="mt-2 rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">保留对账并重新校正</button>
    {!allowed && <p role="status" className="mt-2">{pending
      ? '请求已发送，提交结果待核对。请刷新读取状态；不会自动重发或新建调用。'
      : busy ? '请求处理中，请稍候。' : snapshot.semantic_retry.reason || '当前流程执行中。'}</p>}
  </div>;
}
