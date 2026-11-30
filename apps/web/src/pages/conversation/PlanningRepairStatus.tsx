import type { WorkbenchSnapshot } from '../../types/conversation';
import type { useConversation } from './useConversation';
export function PlanningRepairStatus({ snapshot, state, onEdit }: {
  snapshot: WorkbenchSnapshot | null; state: ReturnType<typeof useConversation>; onEdit: () => void;
}) {
  const repair = snapshot?.planning_repair;
  if (!repair || repair.status === 'VALIDATED') return null;
  const active = repair.status === 'REPAIRING';
  return <section aria-label="规划修复状态" className="mx-auto max-w-3xl rounded-xl border border-emerald-200 bg-white p-4 text-sm">
    <h2 className="font-semibold" role="status">{active ? 'AI正在修复规划' : repair.status === 'NEEDS_CONFIRMATION' ? '修复需要你确认调整' : '规划修复已暂停'} · 第 {repair.rounds} 轮</h2>
    <ul className="mt-2 list-disc pl-5">{repair.issues.map(issue => <li key={issue}>{issue}</li>)}</ul>
    {!active && <div className="mt-3 flex flex-wrap gap-2">
      {repair.has_proposal && <button type="button" disabled={state.busy || state.role !== 'teacher'} onClick={() => void state.reviewPlanningRepair()} className="rounded-lg bg-emerald-700 px-3 py-2 text-white">查看调整方案（不调用AI）</button>}
      <button type="button" onClick={onEdit} className="rounded-lg border px-3 py-2">修改要求并重新理解</button>
    </div>}
  </section>;
}
