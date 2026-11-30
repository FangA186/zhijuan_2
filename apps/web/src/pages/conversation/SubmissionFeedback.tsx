import type { WorkbenchSnapshot } from '../../types/conversation';
import { ConversationTaskFeedback } from './ConversationTaskFeedback';
import { MessageExecution } from './MessageExecution';
import { MessageFileReferences } from './MessageFileReferences';

export function SubmissionFeedback({ snapshot, sending, error, onNext, onExport, onOpenSession, onRetry, retrying = false, compact=false }: {
  snapshot: WorkbenchSnapshot | null; sending: boolean; error: string; onNext: () => void;
  onExport: (type: 'student_pdf' | 'teacher_pdf' | 'json') => void; onOpenSession: (id: string) => void;
  onRetry?: () => void; retrying?: boolean; compact?: boolean;
}) {
  if (!snapshot) return null;
  const index = snapshot.messages.length - 1 - [...snapshot.messages].reverse().findIndex(message => message.role === 'user');
  const recent = !snapshot.messages.some(message => message.role === 'user') ? [] : snapshot.messages.slice(index).filter(message => message.role !== 'system');
  const last = recent[0];
  const task = snapshot.task;
  const explainedFailure = task?.kind === 'template_parse' && task.status === 'FAILED' && task.failure && task.message_id === last?.id;
  const unresolved = task && ['QUEUED', 'RUNNING', 'PAUSED', 'RECONCILING', 'FAILED', 'PARTIAL_FAILED', 'CANCELLED'].includes(task.status);
  const pending = last?.execution?.status === 'PENDING';
  const failed = last?.execution && ['FAILED', 'REJECTED', 'CONFLICT'].includes(last.execution.status);
  const ready = !sending && !error && !unresolved && !pending && !failed && snapshot.guidance?.stage === 'ready_for_input';
  if (!recent.length && !sending && !task && !ready) return null;
  const content = <section aria-label="本次处理反馈" className="mt-5 rounded-xl border border-emerald-950/10 bg-emerald-50/40 p-4 text-sm">
    <h3 className="font-semibold text-zinc-900">本次处理</h3>
    {sending && <p role="status" className="mt-2 text-emerald-900">正在提交，请稍候；收到服务端结果后会显示处理状态，请勿重复发送。</p>}
    {ready && <div className="mt-3 border-t border-emerald-950/10 pt-3" role="status">
      <p>试卷已上传，请前往下一步</p>
      <button type="button" onClick={onNext} className="mt-2 rounded-lg bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800">去确认出卷要求</button>
    </div>}
    <details open={!compact || !!failed} className="wb-submission-messages"><summary>已提交的要求与回复</summary>
    {recent.filter(message => !(explainedFailure && message.id === `assistant:${task.message_id}`)).map(message => <article key={message.id} className="mt-3 border-t border-emerald-950/10 pt-3">
      <p className="mb-1 text-xs font-medium text-zinc-600">{message.role === 'user' ? '你的要求' : '处理回复'}</p>
      <MessageFileReferences message={message} snapshot={snapshot} />
      {message.role === 'assistant' && message.text && <p className="mb-1 whitespace-pre-wrap break-words text-zinc-800">{message.text}</p>}
      {!explainedFailure && message.role === 'user' && message.execution && (message.execution.status !== 'APPLIED' || message.execution.export_type || message.execution.open_session_id || !recent.some(item => item.role === 'assistant' && item.text === message.execution?.summary)) &&
        <MessageExecution execution={message.execution} onExport={onExport} onOpenSession={onOpenSession} />}
    </article>)}</details>
    {!sending && pending && (!task || task.status === 'COMPLETED') && <p role="status" className="mt-3">消息已提交，正在等待处理状态；请勿重复发送。</p>}
    {!sending && task && !ready && !(pending && task.status === 'COMPLETED') && <div className="mt-3"><ConversationTaskFeedback task={task} />
      {!explainedFailure && ['FAILED', 'PARTIAL_FAILED', 'CANCELLED', 'PAUSED'].includes(task.status) && <p role="alert" className="mt-2 text-amber-900">本次处理未完成，请查看处理记录或相关操作后再继续。</p>}
      {task.failure?.recovery === 'replace_source' && snapshot.workflow_mode === 'draft_first_v1' &&
        <a className="mt-2 inline-block underline" href="#reference-source-heading">返回参考试卷，选择新文件</a>}
      {task.status === 'FAILED' && task.failure?.recovery !== 'replace_source' && onRetry && snapshot.files.some(file => file.kind === 'original' && file.source_purpose === 'template') &&
        <button type="button" onClick={onRetry} disabled={retrying}
          className="mt-2 rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-50 disabled:cursor-not-allowed disabled:opacity-50">
          {retrying ? '正在重试…' : '重试这次上传（不用重新选文件）'}
        </button>}
      {task.status === 'RECONCILING' && <p role="status" className="mt-2 text-amber-900">结果尚待核对，系统不会自动重发。请先重新读取状态。</p>}
    </div>}
  </section>;
  return compact && !unresolved && !sending && !pending && !failed && !error
    ? <details className="wb-saved-feedback"><summary>查看处理记录</summary>{content}</details>
    : content;
}
