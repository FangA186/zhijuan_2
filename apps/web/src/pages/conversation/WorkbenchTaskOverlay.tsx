import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import type { useConversation } from './useConversation';
import { WorkbenchDialog } from './WorkbenchDialog';
import { TaskLineAnimation } from './TaskLineAnimation';
import './workbenchTaskOverlay.css';

export function WorkbenchTaskOverlay({ state }: { state: ReturnType<typeof useConversation> }) {
  const snapshot = state.snapshot, task = snapshot?.task;
  const [dismissed, setDismissed] = useState('');
  const [detailsFor, setDetailsFor] = useState('');
  const [now, setNow] = useState(Date.now);
  const active = !!task && ['QUEUED', 'RUNNING'].includes(task.status);
  const key = state.sending ? 'submitting:' + snapshot?.session_id : `${snapshot?.session_id}:${task?.id}:${task?.status === 'RECONCILING' ? 'unknown' : 'active'}`;
  const unknown = !state.sending && task?.status === 'RECONCILING';
  const open = ((state.sending || active) && key !== dismissed) || (unknown && detailsFor === key);
  const offline = active && snapshot?.execution_runtime?.ready === false;
  const disconnected = !state.sending && !!state.error;
  const ticking = open && !unknown && !offline && !disconnected;
  useEffect(() => {
    if (!ticking) return;
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [ticking, key]);
  if (!snapshot || snapshot.workflow_mode !== 'draft_first_v1') return null;
  if (unknown && !open) {
    const canReturn = Boolean(snapshot.controls?.can_return_to_materials && state.role === 'teacher');
    const canArchive = Boolean(snapshot.controls?.can_archive_reconciling && !canReturn && state.role === 'teacher');
    const recover = () => {
      if (canReturn) void state.returnToMaterials();
      else if (canArchive) void state.archiveReconciling();
      else void state.load();
    };
    return <div role="status" aria-label="任务中断提示"
      className="flex shrink-0 items-center justify-between gap-3 border-b border-zinc-200 bg-zinc-50 px-6 py-2 text-xs text-zinc-700">
      <p>{state.error || '上次操作意外中断，未扣费重发。'}</p>
      <button type="button" disabled={state.busy} onClick={recover}
        className="shrink-0 rounded-lg border border-zinc-300 bg-white px-3 py-1 text-xs font-medium text-zinc-800 hover:bg-zinc-100 disabled:opacity-50">
        {canReturn || canArchive ? '恢复使用' : '刷新状态'}
      </button>
    </div>;
  }
  if (!open) return null;
  const queued = task?.status === 'QUEUED';
  const isParse = task?.kind === 'template_parse';
  const runningLabel = task?.kind === 'material_understanding' || task?.stage === 'understanding' ? '正在理解材料' : isParse ? '正在读取参考卷' : task?.stage === 'requirements' ? '正在整理要求'
    : task?.stage === 'draft_generation' ? '正在生成试卷' : '正在处理';
  const title = disconnected ? '进度读取中断' : unknown ? '结果待核对' : offline ? queued ? '等待执行服务恢复' : '执行状态待核对'
    : state.sending ? '正在提交材料' : queued ? '正在等待处理' : runningLabel;
  const detail = disconnected ? state.error : unknown && state.lastRead?.task === task?.id ? `已于 ${state.lastRead.time} 核对，仍未收到最终结果。` : unknown ? '原任务已保留，请重新读取状态，不会自动重发。'
    : offline ? snapshot.execution_runtime?.message : isParse || state.sending ? '处理成功后自动进入考试设置' : '完成后自动更新结果';
  const started = active && !state.sending && !unknown && !offline && !disconnected ? Date.parse(task?.created_at || task?.feedback?.started_at || '') : NaN;
  const seconds = Number.isFinite(started) ? Math.max(0, Math.floor((now - started) / 1000)) : null;
  return <WorkbenchDialog className="wb-global-task-dialog" title={unknown ? '任务结果待核对' : '任务处理中'} close={() => { setDismissed(key); setDetailsFor(''); }}>
    <div className="wb-global-task-content">
      <TaskLineAnimation animate={!offline && !unknown && !disconnected}/>
      <div role="status" aria-live="polite"><h2>{title}</h2><p>{detail}</p></div>
      <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1">
        {active && !queued && !offline && !unknown && typeof task?.feedback?.step === 'number'
          && <small aria-live="polite">处理中 · 第 {task.feedback.step} 步</small>}
        {seconds !== null && <small aria-live="off">{queued ? '已等待' : '已用时'} {seconds < 60 ? `${seconds} 秒` : `${Math.floor(seconds / 60)} 分 ${seconds % 60} 秒`}</small>}
      </div>
      {queued && seconds !== null && seconds >= 45 && !offline && <p className="wb-task-wait-note">仍在排队，可重新读取状态；不要重复提交。</p>}
      <div className="wb-global-task-actions"><button type="button" disabled={state.busy} onClick={() => void state.load()}><RefreshCw size={14}/>刷新状态</button>
        {unknown && snapshot.controls?.can_archive_reconciling && !snapshot.controls?.can_return_to_materials && state.role === 'teacher' &&
          <button type="button" disabled={state.busy} onClick={() => void state.archiveReconciling()}>恢复使用</button>}
        <button type="button" data-dismiss>返回工作台</button></div>
    </div>
  </WorkbenchDialog>;
}
