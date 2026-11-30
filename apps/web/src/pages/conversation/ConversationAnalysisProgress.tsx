import { useEffect, useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { analysisProgress } from './analysisProgress';

export function ConversationAnalysisProgress({ snapshot }: { snapshot: WorkbenchSnapshot | null }) {
  const [now, setNow] = useState(Date.now);
  const taskId = snapshot?.task?.id;
  const view = analysisProgress(snapshot, now);
  const events = (snapshot?.task?.feedback?.events ?? []).slice(-3);
  const lastAt = snapshot?.task?.feedback?.updated_at || events[events.length - 1]?.at;
  const serverAgo = lastAt ? Math.max(0, Math.round((now - new Date(lastAt).getTime()) / 1000)) : null;
  const showing = Boolean(view?.spinning);
  useEffect(() => {
    if (!showing) return;
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [taskId, showing]);
  if (!view) return null;
  return <article aria-label="AI处理进度" className="flex justify-start" data-task-id={view.taskId}>
    <div className="w-full max-w-xl rounded-2xl border border-zinc-200 bg-white p-4 text-xs text-zinc-700 shadow-xs">
      <div role="status" className="flex items-center gap-2 font-semibold text-zinc-900">
        {view.spinning && <span aria-hidden="true" className="h-3 w-3 shrink-0 animate-spin rounded-full border-2 border-zinc-300 border-t-zinc-800" />}
        <span>{view.title}</span>
      </div>
      <p className="mt-2 leading-6">{view.detail}</p>
      {!view.reconciling && view.phases.length > 0 && <ol aria-label="文件分析阶段" className="mt-3 flex flex-wrap gap-x-3 gap-y-2 text-[11px]">
        {view.phases.map((phase, index) => <li key={phase} aria-current={index === view.position ? 'step' : undefined}
          className={index <= view.position ? 'text-zinc-900' : 'text-zinc-400'}>
          <span aria-hidden="true" className="mr-1">{index < view.position ? '✓' : index === view.position ? '●' : '○'}</span>{phase}
        </li>)}
      </ol>}
      {events.length > 0 && <ol aria-label="服务端处理记录" className="mt-3 space-y-1 border-t border-zinc-100 pt-2 text-[11px] text-zinc-500">
        {events.map(event => <li key={`${event.at}-${event.stage}`}>
          {new Date(event.at).toLocaleTimeString('zh-CN', { hour12: false })} · {event.message}
        </li>)}
      </ol>}
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 border-t border-zinc-100 pt-2 text-[11px] text-zinc-500">
        {view.elapsed && !view.reconciling && !view.terminal && <span>{view.elapsedLabel} {view.elapsed}</span>}
        {view.phaseElapsed && !view.terminal && <span>{view.reconciling ? '已待核对' : '当前阶段'} {view.phaseElapsed}</span>}
        {typeof view.pages === 'number' && <span>原卷 {view.pages} 页</span>}
        {view.received && <span>已收到结果 {view.received.toLocaleString()} 字</span>}
        {view.lastOutput && !view.terminal && <span>最近收到结果：{view.lastOutput}前</span>}
        {serverAgo !== null && !view.terminal && <span>服务端更新 {serverAgo} 秒前</span>}
      </div>
    </div>
  </article>;
}
