import { useState } from 'react';
import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { authorizedRetryOperation, authorizedRetryPending } from './semanticRetryRequest';

export function UnknownGenerationReplacement({ snapshot, busy, onReload }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; onReload: () => Promise<unknown>;
}) {
  const [accepted, setAccepted] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const task = snapshot?.task;
  if (!snapshot || !['RECONCILING', 'PAUSED', 'PARTIAL_FAILED'].includes(task?.status || '') || !snapshot.native_layout ||
      snapshot.spec?.generation_mode !== 'student_only' || !task || snapshot.workflow?.generation_job_id !== task.id) return null;
  if (snapshot.generation_shape_repair?.eligible) return null;
  if (task.status === 'PARTIAL_FAILED' && snapshot.generation_retry?.eligible) return null;
  const storage = `zhijuan:unknown-replacement:${snapshot.session_id}:${snapshot.version}:${task.id}`;
  const pending = authorizedRetryPending(storage);
  async function submit() {
    if (!snapshot || !task || !accepted || busy || sending || pending) return;
    setSending(true); setError('');
    try {
      const operation = authorizedRetryOperation(storage, () => api.getWorkbenchSession(snapshot.session_id),
        key => api.retryFailedWorkbenchGeneration(snapshot.session_id, snapshot.version, task.id, key, true));
      await operation(crypto.randomUUID());
      await onReload();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '提交结果待核对，请读取状态，不要重复提交。');
      await onReload().catch(() => undefined);
    } finally { setSending(false); }
  }
  return <section aria-label="未知调用的替代尝试" className="shrink-0 border-b border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-6">
    <p className="font-semibold">出卷尚未完成，保留已完成题与旧调用记录。</p>
    <p>可继续核对或明确放弃旧结果并重新处理未完成题。旧调用和费用记录保留，未知结果仍保持未知，可能再次计费。</p>
    <label className="flex items-start gap-2"><input type="checkbox" checked={accepted} disabled={busy || sending || pending}
      onChange={event => setAccepted(event.target.checked)} />我接受可能再次计费，保留旧调用记录并授权新的替代尝试</label>
    <button type="button" disabled={!accepted || busy || sending || pending} onClick={() => void submit()}
      className="mt-2 rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">保留已完成题并替代未完成调用</button>
    <button type="button" disabled={busy || sending} onClick={() => void onReload()}
      className="ml-2 rounded-lg border border-zinc-400 px-3 py-2 disabled:opacity-40">只读取状态</button>
    {pending && <p role="status">请求已发送，仅核对原请求，不会再次提交。</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
