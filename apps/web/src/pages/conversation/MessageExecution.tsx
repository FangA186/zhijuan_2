import type { ConversationMessage } from '../../types/conversation';
const labels = { APPLIED: '已应用执行', REJECTED: '未应用', CONFLICT: '版本冲突', FAILED: '执行中断' };
export function MessageExecution({ execution, onExport, onOpenSession }: {
  execution: ConversationMessage['execution'];
  onExport: (type: 'student_pdf' | 'teacher_pdf' | 'json') => void;
  onOpenSession: (id: string) => void;
}) {
  if (!execution || execution.status === 'PENDING') return null;
  return <div aria-label="处理结果" className="mt-3 rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs text-zinc-800">
    <div className="font-semibold">{labels[execution.status]}{Number.isInteger(execution.version) ? ` · v${execution.version}` : ''}</div>
    <p className="mt-1 whitespace-pre-wrap break-words text-zinc-600">{execution.summary}</p>
    {execution.export_type && <button type="button" onClick={() => onExport(execution.export_type!)}
      className="mt-2 rounded-lg border border-zinc-300 bg-white px-3 py-1.5">打开成卷导出选项</button>}
    {execution.open_session_id && <button type="button" onClick={() => onOpenSession(execution.open_session_id!)}
      className="mt-2 rounded-lg border border-zinc-300 bg-white px-3 py-1.5">打开已找到的历史会话</button>}
  </div>;
}
