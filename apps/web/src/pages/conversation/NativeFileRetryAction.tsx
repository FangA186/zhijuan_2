import { useState } from 'react';
import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { authorizedRetryOperation, authorizedRetryPending } from './semanticRetryRequest';

export function NativeFileRetryAction({ snapshot, busy, onReload, role = 'teacher' }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; onReload: () => Promise<unknown>; role?: string;
}) {
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const retry = snapshot?.generation_file_retry;
  if (!snapshot || !retry?.eligible || snapshot.generation_shape_repair?.eligible) return null;
  const storage = `zhijuan:native-file-retry:${snapshot.session_id}:${snapshot.version}:${retry.generation_job_id}`;
  const pending = authorizedRetryPending(storage);
  const readOnly = role !== 'teacher';
  async function submit() {
    if (!snapshot || !retry || busy || sending || pending || readOnly) return;
    setSending(true); setError('');
    try {
      await authorizedRetryOperation(storage, () => api.getWorkbenchSession(snapshot.session_id),
        key => api.retryNativeFiles(snapshot.session_id, snapshot.version, retry.generation_job_id, key))(crypto.randomUUID());
      await onReload();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '请刷新核对文件状态。');
      await onReload().catch(() => undefined);
    } finally { setSending(false); }
  }
  return <details open={snapshot.workflow?.stage === 'failed'} aria-label="本地原版式文件重建" className="shrink-0 border-b border-sky-200 bg-sky-50 px-4 py-2 text-xs leading-6">
    <summary className="cursor-pointer font-medium">文件重建 · 保留已完成题目</summary>
    <p>题目和蓝图已保存，只重新生成原版式Word/PDF，不调用模型。</p>
    <button type="button" disabled={busy || sending || pending || readOnly} onClick={() => void submit()}
      className="mt-2 rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">重新生成原版式文件</button>
    {pending && <p role="status">本地文件重建已提交，正在读取状态。</p>}
    {readOnly && <p>仅教师视图可重建文件；当前可预览和下载。</p>}
    {error && <p role="alert">{error}</p>}
  </details>;
}
