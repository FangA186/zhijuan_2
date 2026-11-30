import type { ConversationTask, WorkbenchSnapshot } from '../../types/conversation';

const activeStates = new Set(['QUEUED', 'RUNNING', 'PAUSED', 'RECONCILING']);
const phases = ['等待开始', '读取原卷', 'AI分析', '结构校验', '准备预览'];
const positions: Record<string, number> = { queued: 0, preprocessing: 1, parsing: 2, validating: 3, rendering: 4 };
const titles: Record<string, string> = { QUEUED: '等待后台开始处理', PAUSED: '处理已暂停', RECONCILING: '正在核对任务结果',
  preprocessing: '正在读取原卷', parsing: 'AI 正在分析参考卷', validating: '正在校验结构与分值', rendering: '正在准备结构预览' };
const safeTime = (value?: string | null) => value ? Date.parse(value) : NaN;

export function durationLabel(milliseconds: number) {
  const seconds = Math.max(0, Math.floor(milliseconds / 1000));
  return seconds < 60 ? `${seconds} 秒` : `${Math.floor(seconds / 60)} 分 ${seconds % 60} 秒`;
}

export function analysisProgress(snapshot: WorkbenchSnapshot | null, now: number) {
  const task = snapshot?.task;
  if (task?.id && snapshot?.native_binding?.job_id === task.id) return null;
  if (!snapshot || !task || (!activeStates.has(task.status) && task.status !== 'FAILED')) return null;
  const pending = snapshot.messages.filter(message => message.role === 'user' && message.execution?.status === 'PENDING');
  const message = task.message_id ? snapshot.messages.find(item => item.id === task.message_id) : pending.at(-1);
  if (!message || (task.status === 'FAILED' && message.execution?.status !== 'PENDING')) return null;
  const terminal = task.status === 'FAILED';
  const completion = task.kind === 'template_completion';
  const fileAnalysis = task.kind === 'template_parse' || message.id.startsWith('upload:');
  if (!fileAnalysis && !completion && task.stage !== 'command' && task.kind !== 'workbench_message') return null;
  const created = safeTime(task.created_at || message.created_at);
  const started = safeTime(task.started_at || task.feedback?.started_at);
  const queued = task.status === 'QUEUED';
  const blocked = !terminal && snapshot.execution_runtime?.ready === false;
  const elapsedStart = queued || !Number.isFinite(started) ? created : started;
  const elapsed = Number.isFinite(elapsedStart) ? durationLabel(now - elapsedStart) : null;
  const stageEvent = task.feedback?.events?.filter(event => event.stage === task.stage).at(-1);
  const phaseStart = safeTime(stageEvent?.at);
  const received = task.feedback?.received_chars;
  let detail = terminal ? (task.error || '参考卷解析未完成，原文件已保留。') : queued ? '任务已接收，正在等待后台执行，AI 尚未开始分析。'
    : task.status === 'RECONCILING' ? '上次响应尚未确认，正在核对原任务，请勿重复提交。'
    : task.status === 'PAUSED' ? '任务当前已暂停，尚未完成。'
    : task.stage === 'parsing' ? (received ? 'AI 正在返回结构结果。' : '正在准备或等待 AI 结构结果，尚未收到结果文本。')
    : task.stage === 'preprocessing' ? '正在检查原卷文字、图片和页面。' : fileAnalysis ? '正在处理已收到的结构结果。' : '正在处理这条请求，结果尚未返回。';
  if (completion && !queued && !terminal && task.status !== 'RECONCILING') detail = task.run_id ? '补齐任务已启动，正在等待规划 AI 的结果；尚未开始生成题目。' : '后台已开始处理，正在准备规划 AI 补齐请求；尚未开始生成题目。';
  if (queued && Number.isFinite(created) && now - created > 60_000) detail += ' 排队时间较长，请勿重复发送。';
  if (blocked) detail = queued ? '后台执行服务不可用，任务尚未开始分析。原要求和文件已保留，可中断任务；请勿重复发送。'
    : '后台执行服务已失联，现有运行结果仍待核对；不能确认仍在执行，也不会自动重发。';
  return { taskId: task.id, messageId: message.id, blocked, spinning: !terminal && !blocked && task.status !== 'PAUSED',
    title: blocked ? (queued ? '后台服务不可用，任务未开始' : '后台服务不可用，结果待核对') : completion && task.status === 'RUNNING' ? '正在补齐题型与分值' : terminal ? (completion ? '题型与分值补齐已停止' : '参考卷分析已停止') : titles[task.status] || (task.stage === 'parsing' ? (received ? 'AI 正在返回分析结果' : task.run_id ? '等待 AI 分析结果' : '正在准备 AI 分析') : titles[task.stage]) || '正在处理请求',
    detail, elapsed, elapsedLabel: queued ? '已排队' : '处理用时',
    phaseElapsed: !queued && Number.isFinite(phaseStart) ? durationLabel(now - phaseStart) : null,
    pages: task.feedback?.source_pages, received: typeof received === 'number' && received > 0 ? received : null,
    position: completion ? (queued ? 0 : 1) : positions[task.stage] ?? -1, phases: terminal || blocked ? [] : completion ? ['等待开始', '补齐题型与分值', '校验并进入规划'] : fileAnalysis ? phases : [], terminal,
    lastOutput: lastOutputLabel(task, now), reconciling: task.status === 'RECONCILING' };
}

function lastOutputLabel(task: ConversationTask, now: number) {
  const last = safeTime(task.feedback?.last_output_at);
  return Number.isFinite(last) ? durationLabel(now - last) : null;
}
