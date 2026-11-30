import { useEffect, useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { nativeBindingProgress } from './nativeBindingProgressState';

export function NativeSourceBindingProgress({ snapshot }: { snapshot: WorkbenchSnapshot | null }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  const progress = nativeBindingProgress(snapshot, now);
  if (!progress) return null;
  return <div className="mt-2" aria-label="原版式绑定实际进度">
    <ol className="grid gap-2 sm:grid-cols-3">
      {progress.phases.map((phase, index) => {
        const current = index === progress.position;
        const label = index < progress.position ? '已完成' : current
          ? progress.unknown ? '结果待核对' : progress.failed ? '未通过' : '进行中' : '等待';
        return <li key={phase} aria-current={current ? 'step' : undefined}
          className="rounded border border-sky-200 bg-white px-2 py-1">
          <span className="font-medium">{index + 1}. {phase}</span>
          <span className="ml-2 text-zinc-600">{label}</span>
        </li>;
      })}
    </ol>
    <p className="mt-1 text-zinc-600">{progress.duration
      ? (progress.queued ? '已排队 ' : '已用时 ') + progress.duration + '，按真实任务时间计算。'
      : '任务开始时间尚未确认。'} 时间包含本地检查与等待，不代表完成比例。</p>
    {progress.updated !== null && <p className="text-zinc-500">最近状态更新时间：{new Date(progress.updated).toLocaleTimeString('zh-CN', { hour12: false })}。</p>}
    {progress.unknown && <p role="status" className="text-amber-800">
      上游结果尚未确认，阶段不会标为已完成；只允许读取原任务，不会自动重发或重新规划。
    </p>}
  </div>;
}
