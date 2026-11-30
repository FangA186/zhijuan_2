import { Download, FolderOpen, AlertTriangle, CheckCircle2, Loader2, ChevronRight } from 'lucide-react';
import { api } from '../../lib/api';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { GenerationLiveFeed } from './GenerationLiveFeed';
import { CompletionRetryAction } from './CompletionRetryAction';
import { statusFiles, workbenchStatus } from './workbenchStatus';

const toneClass: Record<string, string> = {
  idle: 'bg-zinc-400', active: 'bg-sky-500 animate-pulse', warning: 'bg-amber-500', success: 'bg-emerald-500'
};
const statusLabels: Record<string, string> = {
  QUEUED: '已排队', RUNNING: '处理中', PAUSED: '已暂停', RECONCILING: '结果待核对',
  COMPLETED: '已完成', PARTIAL_FAILED: '部分失败', FAILED: '未完成', CANCELLED: '已取消'
};

/** The single main-column status card: current step, facts, blockers and one primary action. */
export function WorkbenchStatusCard({ snapshot, busy, state, onOpenPanel }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; state: any; onOpenPanel: (panel: any) => void;
}) {
  const status = workbenchStatus(snapshot);
  const teacher = state.role === 'teacher';
  const files = statusFiles(snapshot);
  const spec = snapshot?.spec;
  const structure = snapshot?.structure;
  const total = structure?.header.total_score_x100 ?? spec?.total_score_x100;
  const duration = structure?.header.duration_minutes ?? spec?.duration_minutes;
  const leaves = structure?.sections.reduce((count, section) =>
    count + section.questions.reduce((sum, question) => sum + Math.max(question.children?.length || 0, 1), 0), 0);
  const fact = (label: string, value: unknown) => value === null || value === undefined || value === '' ? null
    : <span key={label}><span className="text-zinc-400">{label}</span> <span className="text-zinc-800">{String(value)}</span></span>;
  const run = () => {
    const action = status.action;
    if (!action) return;
    if (action.kind === 'panel') return onOpenPanel(action.panel);
    if (!teacher) return;
    if (action.kind === 'retry-completion') return void state.retryCompletion();
    if (action.kind === 'retry-structure') return void state.repairStructure();
    if (action.kind === 'retry-generation') return void state.retryFailedGeneration();
    if (action.kind === 'reload') return void state.load();
  };
  const primaryDisabled = busy || (!teacher && status.action?.kind !== 'panel');
  const primaryLabel = status.action?.kind === 'panel' && status.action.panel === 'requirements' && status.missing.length
    ? '去确认出卷要求' : status.action?.label;
  const live = Boolean(snapshot?.generation_display) || ['generating', 'rendering'].includes(snapshot?.workflow?.stage || '');
  const label = (snapshot?.workflow_mode === 'draft_first_v1' ? status.title : snapshot?.guidance?.status_label) || (snapshot?.task ? statusLabels[snapshot.task.status] : '等待开始');
  const badge = label === status.title ? null : label;
  return <article aria-label="任务状态" className="anim-fade-in-up mx-auto w-full max-w-3xl rounded-2xl border border-zinc-200 bg-white p-4 text-xs shadow-xs">
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div className="flex min-w-0 items-start gap-2">
        <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${toneClass[status.tone]}`} aria-hidden />
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-zinc-900">{status.title}</h2>
          {status.detail && <p className="mt-1 leading-5 text-zinc-600">{status.detail}</p>}
        </div>
      </div>
      {badge && <span className="shrink-0 rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] font-medium text-zinc-700">{badge}</span>}
    </div>

    <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 border-t border-zinc-100 pt-2 text-[11px]">
      {fact('学科', spec?.subject_label)}
      {fact('年级', spec?.grade_label)}
      {fact('教材', spec?.textbook)}
      {snapshot?.workflow_mode !== 'draft_first_v1' && fact('总分', total == null ? null : `${total / 100} 分`)}
      {fact('时长', duration == null ? null : `${duration} 分钟`)}
      {fact('结构', leaves == null ? null : `${structure!.sections.length} 大题 / ${leaves} 小问`)}
      {fact('会话', snapshot ? `v${snapshot.version}` : null)}
    </div>

    {(status.missing.length > 0 || status.blockers.length > 0) && <details className="mt-2 rounded-lg bg-amber-50/70 px-3 py-2 text-[11px] leading-5 text-amber-950">
      <summary className="cursor-pointer font-medium">
        还需确认 {status.missing.length} 项要求{status.blockers.length > 0 ? ` · ${status.blockers.length} 个解析提示` : ''}
      </summary>
      {status.missing.length > 0 && <p className="mt-1">待补：{status.missing.join('、')}</p>}
      {status.blockers.length > 0 && <ul className="mt-1 list-disc pl-4">
        {status.blockers.map(reason => <li key={reason}>{reason}</li>)}
      </ul>}
    </details>}

    {files.length > 0 && <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg bg-zinc-50 px-3 py-2">
      <span className="text-[11px] font-medium text-zinc-500">成卷文件</span>
      {files.slice(0, 4).map(file => file.download_url ? <a key={file.id} download={file.name}
        href={api.resolveTemplateUrl(file.download_url)} title={file.name}
        className="flex max-w-[220px] items-center gap-1 rounded border border-zinc-200 bg-white px-2 py-1 text-[11px] text-zinc-700 hover:bg-zinc-100">
        <Download size={11} className="shrink-0" /><span className="truncate">{file.name}</span>
      </a> : null)}
      <button type="button" onClick={() => onOpenPanel('files')}
        className="flex items-center gap-0.5 text-[11px] text-zinc-500 underline-offset-2 hover:underline">全部文件<ChevronRight size={11} /></button>
    </div>}

    {live && <div className="mt-2"><GenerationLiveFeed snapshot={snapshot!} embedded /></div>}

    <CompletionRetryAction snapshot={snapshot} busy={busy} pending={state.completionRetryPending}
      onRetry={() => void state.retryCompletion()} compact showButton={false} />

    <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-zinc-100 pt-3">
      {status.action && <button type="button" disabled={primaryDisabled} onClick={run}
        className="flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-2 font-medium text-white disabled:opacity-40">
        {status.tone === 'active' ? <Loader2 size={13} className="animate-spin" />
          : status.tone === 'success' ? <CheckCircle2 size={13} />
          : status.tone === 'warning' ? <AlertTriangle size={13} /> : <FolderOpen size={13} />}
        {primaryLabel}
      </button>}
      {!teacher && <p role="note" className="text-[11px] text-zinc-500">当前为{state.role === 'reviewer' ? '审核员' : '管理员'}视图：可查看，不能重发模型调用。</p>}
    </div>
  </article>;
}
