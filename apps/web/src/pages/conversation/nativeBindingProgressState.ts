import type { WorkbenchSnapshot } from '../../types/conversation';

export const bindingPhases = ['原件保真检查', 'AI 图文绑定', '结构校验保存'];
const time = (value?: string | null) => value ? Date.parse(value) : NaN;
export function nativeBindingProgress(snapshot: WorkbenchSnapshot | null, now: number) {
  const binding = snapshot?.native_binding;
  if (!binding?.job_id) return null;
  const task = snapshot?.task?.id === binding.job_id ? snapshot.task : null;
  const started = time(binding.started_at || task?.started_at);
  const created = time(task?.created_at);
  const updated = time(binding.updated_at || task?.updated_at);
  const terminal = ['COMPLETED', 'FAILED', 'CANCELLED'].includes(binding.status || '');
  const end = terminal && Number.isFinite(updated) ? updated : now;
  const beginning = Number.isFinite(started) ? started : created;
  const seconds = Number.isFinite(beginning) ? Math.max(0, Math.floor((end - beginning) / 1000)) : null;
  const duration = seconds === null ? null : seconds < 60 ? seconds + ' 秒' :
    Math.floor(seconds / 60) + ' 分 ' + seconds % 60 + ' 秒';
  let position = ({ preprocessing: 0, parsing: 1, validating: 2, done: 3 } as Record<string, number>)[binding.stage || ''] ?? -1;
  if (binding.status === 'COMPLETED') position = 3;
  if (binding.status === 'RECONCILING' || binding.status === 'FAILED') {
    position = binding.error_code === 'HERMES_NATIVE_BINDING_REJECTED' ? 2
      : binding.error_code === 'HERMES_NATIVE_BINDING_PREPARE_FAILED' ? 0 : task?.run_id ? 1 : -1;
  }
  return { phases: bindingPhases, position, duration, updated: Number.isFinite(updated) ? updated : null,
    queued: binding.status === 'QUEUED', failed: binding.status === 'FAILED',
    unknown: binding.status === 'RECONCILING', terminal };
}
