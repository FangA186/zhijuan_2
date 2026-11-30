import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Loader2 } from 'lucide-react';
import type { RequirementsInterpretation } from '../../types/requirements';
import { duration, requirementActivity } from './requirementsActivityState';

export function RequirementsActivity({ result, unavailable = false, onRefresh }: {
  result: RequirementsInterpretation; unavailable?: boolean; onRefresh?: () => unknown;
}) {
  const [now, setNow] = useState(Date.now());
  const active = ['QUEUED', 'RUNNING'].includes(result.status);
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [active, result.job_id]);
  const state = requirementActivity(result, now, unavailable);
  const Icon = state.failed || state.warning ? AlertTriangle : state.spinning ? Loader2 : CheckCircle2;
  return <div className={state.failed ? 'text-red-800' : state.warning ? 'text-amber-900' : 'text-emerald-900'}>
    <div role={state.failed ? 'alert' : 'status'} className="flex items-center gap-3">
      <Icon size={24} aria-hidden="true" className={`shrink-0 ${state.spinning ? 'motion-safe:animate-spin' : ''}`} />
      <div><h4 className="font-semibold">{state.title}</h4>
        {state.note && <p className="mt-1 text-xs leading-5">{state.note}</p>}</div>
    </div>
    {active && <div aria-live="off" className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-600">
      {!!result.progress?.total_blocks && <span>材料块已处理 {result.progress.completed_blocks}/{result.progress.total_blocks}</span>}
      {!!result.progress?.repair_attempts && <span>已尝试修正 {result.progress.repair_attempts} 次</span>}
      {state.elapsed !== null && <span>已用时 {duration(state.elapsed)}</span>}
      {state.since !== null && <span>最近阶段进展：{duration(state.since)}前</span>}
    </div>}
    {(state.warning || state.failed) && onRefresh && <button type="button" onClick={() => void onRefresh()}
      className="mt-3 rounded-lg border border-current px-3 py-1.5 text-xs">重新读取状态</button>}
  </div>;
}
