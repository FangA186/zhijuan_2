import type { WorkbenchSnapshot } from '../../types/conversation';

const labels: Record<string, string> = { structure: '结构解析', binding: '版式绑定',
  confirmation: '要求确认', upstream: '模型运行' };
const statuses: Record<string, string> = { VALIDATED: '已通过校验', PENDING: '待处理',
  FAILED: '未通过校验', UNSUPPORTED: '需单独验证原版式', UNKNOWN: '结果未知 · 待核对',
  RUNNING: '处理中', CONFIRMED: '已确认', NEEDS_CONFIRMATION: '待确认',
  NEEDS_REVIEW: '待版面核对',
  COMPLETED: '已返回完整结果', TERMINATED: '已确认结束 · 无可用结果', NOT_STARTED: '尚未开始' };

export function ProcessingStages({ snapshot }: { snapshot: WorkbenchSnapshot | null }) {
  const stages = snapshot?.processing_stages;
  if (!stages || (!snapshot?.files.length && !snapshot?.structure)) return null;
  return <section aria-label="分阶段处理状态" className="shrink-0 border-b border-zinc-200 bg-white px-4 py-3 text-xs">
    <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {Object.entries(stages).map(([key, stage]) => <div key={key}>
        <dt className="text-zinc-500">{labels[key]}</dt>
        <dd className="mt-1 font-medium text-zinc-900">{key === 'binding' && stage.status === 'VALIDATED'
          ? '绑定草稿已校验 · 待版面核对' : statuses[stage.status] || '待核对'}</dd>
      </div>)}
    </dl>
    {stages.structure.retained && <p className="mt-2 text-zinc-500">
      已保存通过校验的结构；生成、版式和审核分别核对。
    </p>}
  </section>;
}
