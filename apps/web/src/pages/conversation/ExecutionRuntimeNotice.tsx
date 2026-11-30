import type { WorkbenchSnapshot } from '../../types/conversation';

export function ExecutionRuntimeNotice({ snapshot }: { snapshot: WorkbenchSnapshot | null }) {
  if (snapshot?.execution_runtime?.ready !== false) return null;
  return <section aria-label="后台服务状态" role="status" className="shrink-0 border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs leading-6 text-amber-900">
    {snapshot.execution_runtime.message}
  </section>;
}
