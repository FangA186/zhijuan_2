import { useState } from 'react';
import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { authorizedRetryOperation, authorizedRetryPending } from './semanticRetryRequest';

export function NativeShapeRepairAction({ snapshot, busy, onReload }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; onReload: () => Promise<unknown>;
}) {
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const repair = snapshot?.generation_shape_repair;
  if (!snapshot || !repair?.eligible || snapshot.task?.id !== repair.generation_job_id) return null;
  const storage = `zhijuan:native-shape-repair:${snapshot.session_id}:${snapshot.version}:${repair.job_version}`;
  const pending = authorizedRetryPending(storage);
  async function submit() {
    if (!snapshot || !repair || busy || sending || pending) return;
    setSending(true); setError('');
    try {
      const operation = authorizedRetryOperation(storage, () => api.getWorkbenchSession(snapshot.session_id),
        key => api.repairNativeGeneratedShape(snapshot.session_id, snapshot.version, repair.generation_job_id, key));
      await operation(crypto.randomUUID()); await onReload();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '提交结果待核对，请刷新读取，不要重发。');
      await onReload().catch(() => undefined);
    } finally { setSending(false); }
  }
  return <section aria-label="原版式题面定向修复" className="shrink-0 border-b border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-6">
    <p className="font-semibold">第{repair.numbers.join('、')}题的文字或图形需要修正，才能清晰放入原版式。</p>
    <p>其他题目和蓝图保留；原题及检查记录保留为历史版本。只为这些题新建修复调用，可能再次计费。</p>
    <button type="button" disabled={busy || sending || pending} onClick={() => void submit()}
      className="mt-2 rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">仅修复这{repair.numbers.length}题</button>
    {pending && <p role="status">修复请求已提交，正在读取原请求状态。</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
