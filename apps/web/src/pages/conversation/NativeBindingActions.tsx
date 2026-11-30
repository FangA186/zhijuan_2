import { useState } from 'react';
import { NativeSourceBindingProgress } from './NativeSourceBindingProgress';
import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { canNativeAction, nativeActionPending, performNativeAction, type NativeAction } from './nativeBindingRequest';

export function nativeBindingLabel(snapshot: WorkbenchSnapshot): string {
  const binding = snapshot.native_binding;
  if (binding?.status === 'QUEUED') return '原版式绑定已排队，尚未开始分析。';
  if (binding?.status === 'RUNNING' && binding.stage === 'validating') return 'AI 绑定响应已保存，正在校验结构并保存原生版式。';
  if (binding?.status === 'RUNNING') return binding.stage === 'preprocessing'
    ? '正在本地验证原件与等价版式；尚未开始 AI 绑定。'
    : snapshot.task?.id === binding.job_id && snapshot.task?.run_id
      ? '正在进行一次 AI 原版式绑定。' : '正在准备 AI 原版式绑定，等待模型准入确认。';
  if (binding?.status === 'RECONCILING') return '绑定结果待核对；不会重新发起模型调用。';
  if (binding?.status === 'FAILED') return '原版式绑定未通过，原结构与已完成蓝图保留。';
  if (snapshot.plan_resume?.eligible) return '原版式与已完成蓝图已就绪。';
  return '继续完成原版式绑定，保留原结构与已完成蓝图。';
}
export function NativeBindingActions({ snapshot, busy = false, onReload, role = 'teacher' }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; onReload: () => Promise<unknown>; role?: string;
}) {
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  if (snapshot?.guidance?.stage === 'ready_for_input') return null;
  if (snapshot?.workflow?.generation_job_id) return null;
  if (!snapshot?.structure || (!snapshot.native_binding?.eligible &&
      !snapshot.native_binding?.job_id && !snapshot.plan_resume?.eligible)) return null;
  const binding = snapshot.native_binding;
  const readOnly = role !== 'teacher';
  const pending = nativeActionPending(snapshot, 'bind') || nativeActionPending(snapshot, 'resume');
  async function submit(action: NativeAction) {
    if (!snapshot || !canNativeAction(snapshot, action, busy || sending || readOnly)) return;
    setSending(true); setError('');
    try {
      await performNativeAction(api, snapshot, action, crypto.randomUUID());
      await onReload();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '提交结果尚未确认，请读取原任务。');
      await onReload().catch(() => undefined);
    } finally { setSending(false); }
  }
  async function read() {
    if (!snapshot || sending) return;
    setSending(true); setError('');
    try {
      if (binding?.status === 'RECONCILING' && binding.job_id) {
        await api.reconcileNativeBinding(snapshot.session_id, binding.job_id);
      }
      await onReload();
    } catch { setError('暂时无法读取原任务；不会自动重发。'); }
    finally { setSending(false); }
  }
  return <section aria-label="原版式绑定与蓝图继续" className="shrink-0 border-b border-zinc-200 bg-sky-50 px-4 py-3 text-xs leading-6">
    <p className="font-semibold">{nativeBindingLabel(snapshot)}</p>
    <NativeSourceBindingProgress snapshot={snapshot} />
    <p>仅复刻原版式，不切换普通排版。绑定和出题可能产生模型费用；不会重复规划。</p>
    <div className="mt-2 flex flex-wrap gap-2">
      {!snapshot.native_layout && <button type="button" onClick={() => void submit('bind')}
        disabled={!canNativeAction(snapshot, 'bind', busy || sending || readOnly)}
        className="rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">
        {binding?.can_retry ? '修复已确认失败的原生绑定' : '完成原生版式绑定'}
      </button>}
      {snapshot.plan_resume?.eligible && <button type="button" onClick={() => void submit('resume')}
        disabled={!canNativeAction(snapshot, 'resume', busy || sending || readOnly)}
        className="rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">复用原蓝图，按原版式继续生成</button>}
      <button type="button" onClick={() => void read()} disabled={busy || sending}
        className="rounded-lg border border-zinc-400 px-3 py-2 disabled:opacity-40">读取原任务状态</button>
    </div>
    {readOnly && <p>仅教师视图可发起版式绑定或继续生成。</p>}
    {pending && <p role="status">请求已发送；当前只读取状态，不会重复提交。若任务已明确失败，需新的显式修复授权。</p>}
    {!binding?.eligible && !snapshot.native_layout && <p>{binding?.reason || '原版式尚未满足绑定条件。'}</p>}
    {error && <p role="alert" className="break-words text-red-700">{error}</p>}
  </section>;
}
