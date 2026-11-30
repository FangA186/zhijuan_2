import type { WorkbenchSnapshot } from '../../types/conversation';

export function canRepairStructure(snapshot: WorkbenchSnapshot | null, busy = false, requested = ''): boolean {
  const repair = snapshot?.structure_repair;
  return Boolean(!busy && repair?.eligible && (!repair.attempted || repair.repeat_authorized) && requested !== repair.parent_job_id &&
    snapshot?.task?.status === 'FAILED' && snapshot.task.id === repair.parent_job_id);
}

export function StructureRepairAction({ snapshot, busy, requested, onRepair }: {
  snapshot: WorkbenchSnapshot | null; busy?: boolean; requested?: string; onRepair: () => void;
}) {
  const repair = snapshot?.structure_repair;
  if (!repair || (!repair.eligible && !repair.attempted)) return null;
  const allowed = canRepairStructure(snapshot, busy, requested);
  return <div className="shrink-0 border-b border-zinc-200 bg-amber-50 px-4 py-3 text-xs">
    <p>修复结构绑定将调用模型，产生一次新的受限修复任务；不生成答案，不重跑原解析任务。
      {repair.repeat_authorized ? '当前原卷已获准继续修复，每次提交仅发起一次。' : '每个原任务仅允许修复一次。'}</p>
    <div className="mt-2 flex flex-wrap items-center gap-3">
      <button type="button" disabled={!allowed} onClick={() => { if (allowed) onRepair(); }}
        className="rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">修复结构绑定</button>
      {!allowed && <span role="status">{requested === repair.parent_job_id
        ? '修复请求已发送，请重新读取状态核对结果；不会自动重发。' : repair.reason || '当前任务不允许再次修复。'}</span>}
    </div>
  </div>;
}
