import type { WorkbenchSnapshot } from '../../types/conversation';
import { WorkbenchControls } from './WorkbenchControls';
import { CompletionRetryAction } from './CompletionRetryAction';
import { NativeShapeRepairAction } from './NativeShapeRepairAction';
import { UnknownGenerationReplacement } from './UnknownGenerationReplacement';
import { NativeBindingActions } from './NativeBindingActions';
import { StructureRepairAction } from './StructureRepairAction';
import { SemanticRetryAction } from './SemanticRetryAction';
import { FailedGenerationRetryAction } from './FailedGenerationRetryAction';

/** Actions panel: every explicit retry/repair entry stays out of the main column. */
export function WorkbenchRailActions({ snapshot, busy, state }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; state: any;
}) {
  const active = ['QUEUED', 'RUNNING', 'RECONCILING'].includes(snapshot?.task?.status || '');
  return <div className="text-xs">
    <WorkbenchControls key={snapshot?.session_id} snapshot={snapshot} busy={Boolean(busy)}
      role={state.role} onReload={() => state.load()} />
    <CompletionRetryAction snapshot={snapshot} busy={Boolean(busy)} pending={state.completionRetryPending}
      onRetry={() => void state.retryCompletion()} />
    <NativeShapeRepairAction snapshot={snapshot} busy={Boolean(busy)} onReload={() => state.load()} />
    <UnknownGenerationReplacement snapshot={snapshot} busy={Boolean(busy)} onReload={() => state.load()} />
    <NativeBindingActions snapshot={snapshot} busy={Boolean(busy)} role={state.role} onReload={() => state.load()} />
    {snapshot?.native_layout && !active && <details className="shrink-0 border-b border-zinc-200 bg-amber-50 px-4 py-2">
      <summary className="cursor-pointer font-medium">重新校正原卷绑定</summary>
      <p className="mt-1 leading-5">根据原件校正材料与表格归属，会调用一次模型并使当前确认失效；完成后需重新核对。</p>
      <button type="button" disabled={state.role !== 'teacher' || busy}
        className="mt-2 rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40"
        onClick={() => void state.rebindSemantics()}>校正材料与表格绑定</button>
      {state.role !== 'teacher' && <p className="mt-1">仅教师视图可校正原卷绑定。</p>}
      {busy && <p role="status" className="mt-1">请求处理中，请稍候。</p>}
    </details>}
    <StructureRepairAction snapshot={snapshot} busy={Boolean(busy)}
      requested={state.repairRequested} onRepair={state.repairStructure} />
    <SemanticRetryAction snapshot={snapshot} busy={Boolean(busy)} pending={state.semanticRetryPending}
      onRetry={() => void state.retrySemantics()} />
    <FailedGenerationRetryAction snapshot={snapshot} busy={Boolean(busy)} pending={state.failedGenerationRetryPending}
      onRetry={() => void state.retryFailedGeneration()} />
  </div>;
}
