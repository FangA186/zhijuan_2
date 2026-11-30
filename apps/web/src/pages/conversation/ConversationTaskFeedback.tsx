import { useEffect, useState } from 'react';
import type { ConversationTask } from '../../types/conversation';

const stages: Record<string, string> = {
  queued: '等待处理', preprocessing: '预处理', preparing: '预处理', extracting: '预处理',
  parsing: 'AI 解析', validating: '校验', validation: '校验',
  planning: '规划试卷', generation: '生成试卷', generating: '生成试卷', writing: '生成题目', rendering_paper: '生成试卷文件',
  rendering: '生成空白文件', blank_rendering: '生成空白文件', generating_blank: '生成空白文件',
  completed: '完成', done: '完成', failed: '失败', cancelled: '已取消', reconciling: '结果待核对',
};
const statuses = { QUEUED: '已排队', RUNNING: '处理中', RECONCILING: '结果待核对',
  COMPLETED: '已完成', PARTIAL_FAILED: '部分失败', PAUSED: '已暂停', FAILED: '失败', CANCELLED: '已取消' };
const unknownResultCodes = ['HERMES_UPSTREAM_RESULT_UNKNOWN', 'HERMES_STREAM_INCOMPLETE'];
export function taskStageLabel(task: ConversationTask): string {
  if (task.status === 'QUEUED') return '等待处理';
  if (task.status === 'COMPLETED') return '完成';
  if (task.status === 'FAILED') return '失败';
  if (task.status === 'PARTIAL_FAILED') return '部分题目生成失败';
  if (task.status === 'PAUSED') return '任务已暂停';
  if (task.status === 'CANCELLED') return '已取消';
  if (task.status === 'RECONCILING') return '结果待核对';
  return stages[task.stage?.toLowerCase()] || '处理阶段待确认';
}
export function taskExplanation(task: ConversationTask): string {
  if (task.kind === 'template_parse' && task.status === 'FAILED' && task.failure) return task.failure.summary;
  if (task.error_code === 'HERMES_PDF_RENDER_ENVIRONMENT') {
    return '文件已上传，但服务器 PDF 字体或中文映射环境未能完成渲染；尚未调用模型。原件已保留，请修复环境后重试，无需重新上传。';
  }
  if (task.error_code && unknownResultCodes.includes(task.error_code)) {
    return '解析连接中断，最终结果尚待核对。已收到的字符不代表结构完整，系统不会自动重新发起解析。';
  }
  if (task.status === 'RECONCILING') return '本次执行结果尚待核对，暂不能确认任务完成。';
  if (task.status === 'FAILED') return '本次处理未完成，尚不能使用本次结果。请保留诊断信息用于排查。';
  if (task.status === 'PARTIAL_FAILED') return '部分题目未完成或检查失败，整卷尚未完成；已保存的结果会保留。';
  if (task.status === 'PAUSED') return '任务已暂停，已保存的进度会保留。';
  if (task.status === 'CANCELLED') return '本次任务已取消。';
  if (task.status === 'COMPLETED') return '本次任务已完成。';
  if (task.status === 'QUEUED') return '任务已排队，等待服务开始处理。';
  return '任务正在处理，阶段变化以服务返回的信息为准。';
}
export function validCount(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}
function timestamp(value?: string): number | null {
  const result = value ? Date.parse(value) : NaN;
  return Number.isFinite(result) ? result : null;
}
function timeLabel(value?: string): string | null {
  const time = timestamp(value);
  return time === null ? null : new Date(time).toLocaleTimeString('zh-CN', { hour12: false });
}
export function elapsedLabel(task: ConversationTask, now: number): string | null {
  const start = timestamp(task.feedback?.started_at);
  const active = ['QUEUED', 'RUNNING', 'RECONCILING'].includes(task.status);
  const end = active ? now : timestamp(task.feedback?.updated_at);
  if (start === null || end === null || end < start) return null;
  const seconds = Math.floor((end - start) / 1000);
  return seconds < 60 ? `${seconds} 秒` : `${Math.floor(seconds / 60)} 分 ${seconds % 60} 秒`;
}
function diagnostic(value?: string | null): string | null {
  return value && /^[A-Za-z0-9._:-]{1,160}$/.test(value) ? value : null;
}

export function ConversationTaskFeedback({ task }: { task: ConversationTask }) {
  const [now, setNow] = useState(Date.now);
  const active = ['QUEUED', 'RUNNING', 'RECONCILING'].includes(task.status);
  useEffect(() => {
    if (!active || timestamp(task.feedback?.started_at) === null) return;
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [task.id, active, task.feedback?.started_at]);
  const feedback = task.feedback;
  const elapsed = elapsedLabel(task, now);
  const updated = timeLabel(feedback?.updated_at);
  const lastOutput = timeLabel(feedback?.last_output_at);
  const summary = [
    validCount(feedback?.section_count) ? `${feedback.section_count} 个大题` : null,
    validCount(feedback?.question_count) ? `${feedback.question_count} 个小题` : null,
    validCount(feedback?.unresolved_count) ? `${feedback.unresolved_count} 项待确认` : null,
  ].filter(Boolean);
  const errorCode = diagnostic(task.error_code);
  const runId = diagnostic(task.run_id);
  const events = feedback?.events?.slice(-6) || [];
  const warning = ['FAILED', 'PARTIAL_FAILED', 'PAUSED', 'RECONCILING', 'CANCELLED'].includes(task.status);
  return <article aria-label="当前任务反馈" className={`task-feedback anim-fade-in-up max-w-2xl border p-4 text-xs leading-5 ${warning ? 'task-feedback-warning' : ''}`}>
    <div role="status" className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-2">
        {active && <span aria-hidden className="h-3 w-3 animate-spin rounded-full border-2 border-current/30 border-t-current" />}
        <h2 className="text-sm font-semibold">{taskStageLabel(task)}</h2>
      </div>
      <span className="task-feedback-badge rounded-full px-2 py-0.5">{statuses[task.status]}</span>
    </div>
    <p className="mt-2 break-words">{taskExplanation(task)}</p>
    {task.kind === 'template_parse' && task.status === 'FAILED' && task.failure &&
      <p role="alert" className="mt-2 break-words font-medium">{task.failure.action}</p>}
    {active && feedback?.upstream && validCount(feedback.upstream.retry_count) && validCount(feedback.upstream.retry_limit) &&
      <p role="status" className="mt-2 break-words">{({ SERVER: '模型服务繁忙或内部错误', RATE_LIMIT: '模型服务限流', TIMEOUT: '模型服务响应超时', TRANSPORT: '模型服务连接异常', EMPTY_RESPONSE: '模型服务返回空响应' } as Record<string, string>)[feedback.upstream.reason] || '模型请求遇到异常'}
        {validCount(feedback.upstream.http_status) && `（HTTP ${feedback.upstream.http_status}）`}；已重试 {feedback.upstream.retry_count}/{feedback.upstream.retry_limit} 次，正在等待模型结果。无需重复提交。</p>}
    {!task.failure && feedback?.message && <p className="mt-1 break-words">{feedback.message.slice(0, 320)}</p>}
    {validCount(task.total_questions) && task.total_questions > 0 && validCount(task.completed_questions)
      && task.completed_questions <= task.total_questions && <p className="mt-2 font-medium">
        题目进度：{task.completed_questions} / {task.total_questions} 道题；检查与复核结果另行保留。
      </p>}
    {!feedback && <p className="task-feedback-muted mt-1">当前服务仅提供阶段信息，尚未提供详细任务反馈。</p>}
    <div className="task-feedback-muted mt-3 flex flex-wrap gap-x-4 gap-y-1">
      {task.file_parser && <span>文件读取 · {task.file_parser === 'legacy' ? '原解析器' : 'MinerU 4.0.12'}</span>}
      {validCount(feedback?.source_pages) && <span>输入页面 {feedback.source_pages} 页/张</span>}
      {validCount(feedback?.received_chars) && <span>{active ? '已接收结构字符' : '本次接收结构字符'}：{feedback.received_chars}</span>}
      {updated && <span>最近更新 {updated}</span>}
      {lastOutput && <span>最近收到结构字符 {lastOutput}</span>}
      {elapsed && <span aria-live="off">已用时 {elapsed}</span>}
    </div>
    {summary.length > 0 && <p className="mt-2 font-medium">本次已校验结构：{summary.join(' · ')}</p>}
    {(events.length > 0 || errorCode || runId) && <details className="mt-3 border-t border-current/10 pt-2">
      <summary className="cursor-pointer">阶段记录与诊断信息</summary>
      <div className="mt-2 max-h-44 space-y-2 overflow-y-auto break-words">
        {events.map((event, index) => <p key={`${event.at}:${index}`}>
          {timeLabel(event.at) || '时间未提供'} · {stages[event.stage.toLowerCase()] || '阶段待确认'} · {event.message.slice(0, 160)}
        </p>)}
        {errorCode && <p>诊断码：<code className="break-all">{errorCode}</code></p>}
        {runId && <p>运行 ID：<code className="break-all">{runId}</code></p>}
        <p>任务 ID：<code className="break-all">{task.id}</code></p>
      </div>
    </details>}
  </article>;
}
