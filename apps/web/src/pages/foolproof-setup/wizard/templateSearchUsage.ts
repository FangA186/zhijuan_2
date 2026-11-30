import type { TemplateSearchJob } from '../../../types/regionalTemplate';

const LABELS: Record<string, string> = {
  input_tokens: '输入 token', output_tokens: '输出 token',
  cache_read_input_tokens: '缓存读取 token', cache_creation_input_tokens: '缓存写入 token',
};

export function templateSearchUsage(job: TemplateSearchJob): string {
  const totals: Record<string, number> = {};
  for (const call of job.tool_calls || []) {
    for (const [key, value] of Object.entries(call.usage || {})) {
      if (key in LABELS && typeof value === 'number' && Number.isFinite(value) && value >= 0) {
        totals[key] = (totals[key] || 0) + value;
      }
    }
  }
  return Object.entries(totals).map(([key, value]) => `${LABELS[key]} ${value}`).join(' · ');
}
