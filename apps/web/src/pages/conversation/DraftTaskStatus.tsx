import { useEffect, useState } from 'react';
import { Loader2, AlertTriangle } from 'lucide-react';
import type { WorkbenchSnapshot } from '../../types/conversation';

export function DraftTaskStatus({ snapshot }: { snapshot: WorkbenchSnapshot }) {
  const [now, setNow] = useState(Date.now());
  const status = snapshot.task?.status || snapshot.draft_first?.job_status;
  const active = status === 'RUNNING' || status === 'QUEUED';
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [active]);
  const started = snapshot.task?.feedback?.started_at;
  const seconds = started ? Math.max(0, Math.floor((now - Date.parse(started)) / 1000)) : null;
  return <div role={active ? 'status' : 'alert'} className="flex items-start gap-3 rounded-xl border bg-white p-6 text-sm">
    {active ? <Loader2 aria-hidden="true" className="shrink-0 motion-safe:animate-spin" /> : <AlertTriangle aria-hidden="true" className="shrink-0 text-amber-700" />}
    <div><p className="font-medium">{status === 'RUNNING' ? '正在生成无分值初稿' : status === 'QUEUED' ? '初稿任务排队中' : status === 'RECONCILING' ? '初稿结果待核对' : '初稿尚未完成'}</p>
      <p className="mt-2 text-zinc-600">{active ? '任务已提交，结果会自动显示，请勿重复发送。' : snapshot.draft_first?.error || '请到确认基本信息阶段查看或提交任务。'}</p>
      {active && seconds !== null && <p className="mt-2 text-zinc-500" aria-live="off">已用时 {Math.floor(seconds / 60)}分{seconds % 60}秒</p>}
    </div>
  </div>;
}
