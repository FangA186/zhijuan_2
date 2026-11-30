import type { RequirementsInterpretation } from '../../types/requirements';
export function requirementActivity(result: RequirementsInterpretation, now: number, unavailable = false) {
  const active = ['QUEUED', 'RUNNING'].includes(result.status);
  const age = (value?: string) => value && Number.isFinite(Date.parse(value)) ? Math.max(0, Math.floor((now - Date.parse(value)) / 1000)) : null;
  const observed = age(result.progress?.observed_at), since = age(result.progress?.updated_at);
  const offline = active && (unavailable || (observed !== null && observed > 20));
  const slow = active && !offline && since !== null && since >= 180;
  const labels = { QUEUED: '等待处理', RUNNING: { reading: '正在读取材料', merging: '正在汇总要求',
    repairing: '正在修正理解结果', reviewing: '正在复核要求' }[result.progress?.phase || 'merging'],
    PAUSED: '处理已暂停', RECONCILING: '结果尚未确认', FAILED: '需求理解失败', CANCELLED: '处理已取消',
    COMPLETED: '请核对理解结果', CONFIRMED: '要求已确认' };
  return { active, spinning: active && !offline && !slow, warning: offline || slow || ['PAUSED', 'RECONCILING'].includes(result.status),
    failed: result.status === 'FAILED', title: offline ? '进度连接中断' : slow ? '等待模型返回，暂无新进展' : labels[result.status],
    note: offline ? '暂时无法确认任务是否仍在运行，请重新读取状态。'
      : slow ? '超过 3 分钟没有阶段进展，不能据此判定失败；请查看状态，勿重复提交。'
      : result.status === 'RECONCILING' ? '原调用结果待核对，不会自动重发。'
      : active ? '尚未开始出题，完成后需要你确认要求。' : '',
    elapsed: age(result.progress?.created_at), since };
}
export function duration(seconds: number) {
  return `${Math.floor(seconds / 60)}分${String(seconds % 60).padStart(2, '0')}秒`;
}
