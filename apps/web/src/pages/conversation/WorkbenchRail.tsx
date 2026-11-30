import { Activity, ClipboardList, FolderOpen, Terminal, Wrench, X } from 'lucide-react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { WorkbenchRailStatus } from './WorkbenchRailStatus';
import { WorkbenchRailFiles } from './WorkbenchRailFiles';
import { WorkbenchRailActions } from './WorkbenchRailActions';
import { WorkbenchRailDebug } from './WorkbenchRailDebug';
import { ConversationGuidanceCard } from './ConversationGuidanceCard';

export type RailPanel = 'status' | 'requirements' | 'files' | 'actions' | 'debug';

const items: { key: RailPanel; label: string; Icon: typeof Activity }[] = [
  { key: 'status', label: '任务状态', Icon: Activity },
  { key: 'requirements', label: '出卷要求', Icon: ClipboardList },
  { key: 'files', label: '文件与版式', Icon: FolderOpen },
  { key: 'actions', label: '可用操作', Icon: Wrench },
  { key: 'debug', label: '模型原始事件', Icon: Terminal },
];

export interface LayoutActions {
  prepare: (templateId: string) => Promise<void>;
  render: (layout: NonNullable<WorkbenchSnapshot['reference_layout']>) => Promise<void>;
  adaptOverflow: (layout: NonNullable<WorkbenchSnapshot['reference_layout']>) => Promise<void>;
}

/** Right icon rail: every secondary panel (status, requirements, files, actions, debug). */
export function WorkbenchRail({ snapshot, busy, state, panel, onPanel, layout }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; state: any;
  panel: RailPanel | null; onPanel: (panel: RailPanel | null) => void; layout: LayoutActions;
}) {
  const title = items.find(item => item.key === panel)?.label;
  const hasDebug = Boolean(snapshot?.debug_events?.length || snapshot?.debug_text);
  const control: any = snapshot?.controls;
  const confirmed = Boolean(snapshot?.workflow?.confirmed_template)
    || ['in_progress', 'completed'].includes(snapshot?.guidance?.stage || '');
  const actionsNeeded = Boolean(control?.can_interrupt || control?.pending
    || (control?.revision && control.revision.status === 'DRAFT')
    || snapshot?.structure_repair?.eligible || snapshot?.semantic_retry?.eligible
    || snapshot?.generation_retry?.eligible || snapshot?.completion_retry?.eligible
    || snapshot?.generation_file_retry?.eligible || snapshot?.generation_shape_repair?.eligible
    || (confirmed && (snapshot?.native_binding?.eligible || snapshot?.plan_resume?.eligible))
    || (confirmed && control?.can_edit));
  const visible = items
    .filter(item => item.key !== 'debug' || hasDebug)
    .filter(item => item.key !== 'actions' || actionsNeeded);
  return (
    <aside className="relative flex w-12 shrink-0 flex-col items-center gap-2 border-l border-zinc-200 bg-white py-3">
      {visible.map(({ key, label, Icon }) => <button key={key} type="button" aria-label={label} title={label}
        aria-pressed={panel === key} onClick={() => onPanel(panel === key ? null : key)}
        className={`rounded-lg p-2 ${panel === key ? 'bg-zinc-900 text-white' : 'text-zinc-600 hover:bg-zinc-100'}`}>
        <Icon size={16} />
      </button>)}
      {panel && <div role="dialog" aria-label={title}
        className="absolute right-full top-0 z-30 flex h-full w-[min(720px,calc(100vw-3rem))] flex-col overflow-y-auto rounded-l-xl border-l border-zinc-200 bg-white shadow-2xl">
        <header className="sticky top-0 z-10 flex items-center justify-between gap-2 border-b border-zinc-200 bg-white px-4 py-2">
          <h2 className="text-xs font-semibold text-zinc-900">{title}</h2>
          <button type="button" aria-label="关闭面板" onClick={() => onPanel(null)}
            className="rounded p-1 text-zinc-500 hover:bg-zinc-100"><X size={14} /></button>
        </header>
        <div className="min-w-0 flex-1">
          {panel === 'status' && <WorkbenchRailStatus snapshot={snapshot} />}
          {panel === 'requirements' && <div className="px-3 py-2">
            {snapshot?.guidance ? <ConversationGuidanceCard guidance={snapshot.guidance} busy={busy} progressUnavailable={Boolean(state.error) || snapshot.execution_runtime?.ready === false} onRefreshProgress={() => state.load()}
              reusePlanReady={snapshot.plan_resume?.eligible === true}
              generationStarted={Boolean(snapshot.workflow?.generation_job_id)} onSubmit={state.submitGuidance} interpretation={snapshot.requirements_interpretation} onInterpret={state.interpretRequirements} onConfirmInterpretation={state.confirmRequirements} onReconcile={state.reconcileRequirements} onResume={state.resumeRequirements}
              onOpenActions={() => onPanel('actions')} />
              : <p className="text-xs leading-5 text-zinc-500">上传参考卷并完成结构解析后，这里会显示需要确认的出卷要求。</p>}
          </div>}
          {panel === 'files' && <WorkbenchRailFiles snapshot={snapshot} busy={busy} state={state} layout={layout} />}
          {panel === 'actions' && <WorkbenchRailActions snapshot={snapshot} busy={busy} state={state} />}
          {panel === 'debug' && <WorkbenchRailDebug snapshot={snapshot} />}
        </div>
      </div>}
    </aside>
  );
}

