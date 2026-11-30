import type { TemplateParseJob } from '../types/templateDocument';

export function templateParseStage(stage?: string) {
  return ({ queued: '排队中', preprocessing: '读取原件', parsing: 'AI 正在识别试卷',
    validating: '核对内容与结构', persisting: '保存草稿', done: '解析完成',
    completed: '解析完成', running: '正在解析', reconciling: '等待核实解析结果',
    cancelled: '已取消', failed: '解析失败' } as Record<string, string>)[stage?.toLowerCase() || 'queued'] || '等待服务端进度';
}

export function templateParseUsage(job: TemplateParseJob | null) {
  const rows = Array.isArray(job?.usage) ? job.usage : job?.usage ? [job.usage] : [];
  const totals = rows.map(row => row && typeof row === 'object' ? (row as Record<string, unknown>).total_tokens : null);
  const known = totals.filter((value): value is number => typeof value === 'number' && Number.isFinite(value) && value >= 0);
  if (!known.length) return '等待服务返回用量';
  const total = known.reduce((sum, value) => sum + value, 0).toLocaleString('zh-CN');
  return known.length === rows.length ? `已报告 ${total} tokens` : `已报告至少 ${total} tokens，部分用量待核实`;
}

export const TEMPLATE_PARSE_STEPS = ['排队', '读取原卷', 'AI 识别', '核对并保存'];

export function templateParseProgress(job: TemplateParseJob | null, now = Date.now()) {
  const active = !job || ['QUEUED', 'RUNNING', 'RECONCILING'].includes(job.status);
  const stage = (job?.stage || job?.status || 'queued').toLowerCase();
  const index = job?.status === 'COMPLETED' ? 4 : ({ queued: 0, preprocessing: 1, parsing: 2,
    validating: 3, persisting: 3 } as Record<string, number>)[stage] ?? null;
  const start = Date.parse(job?.created_at || '');
  const end = active ? now : Date.parse(job?.updated_at || '');
  const seconds = Number.isFinite(start) && Number.isFinite(end) ? Math.max(0, Math.floor((end - start) / 1000)) : null;
  return { active, index, seconds, elapsed: seconds === null ? '正在读取开始时间' : `${Math.floor(seconds / 60)} 分 ${seconds % 60} 秒` };
}
