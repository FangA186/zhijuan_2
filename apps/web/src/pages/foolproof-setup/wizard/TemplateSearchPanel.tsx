import React from 'react';
import type { ExamSpec } from '../../../types/spec';
import type { RegionSelection, TemplateCandidate, TemplateSearchJob } from '../../../types/regionalTemplate';
import type { useTemplateSearch } from './useTemplateSearch';
import { templateSearchUsage } from './templateSearchUsage';

interface Props {
  spec: ExamSpec; target: RegionSelection | null; targetLabel: string; prompt: string;
  setPrompt: (value: string) => void; search: ReturnType<typeof useTemplateSearch>;
  candidates: TemplateCandidate[]; selectedId: string; candidateRegion: (candidate: TemplateCandidate) => string;
  onSelect: (id: string) => void; onSearch: () => void;
}

const STATUS: Record<string, string> = {
  QUEUED: '排队中', RUNNING: '检索中', RECONCILING: '外部结果对账中', COMPLETED: '检索完成',
  SUCCEEDED: '检索完成', FAILED: '检索失败', CANCELLED: '已取消', TIMED_OUT: '检索超时', UNKNOWN: '结果未知',
  NO_RESULTS: '无结果',
};

function progressText(job: TemplateSearchJob): string {
  const value = job.progress;
  if (!value) return '';
  return `搜索 ${value.searches_used ?? '?'} / ${value.search_limit ?? '?'} · 网页读取 ${value.reads_used ?? '?'} / ${value.read_limit ?? '?'} · 候选 ${value.candidate_count ?? '?'} / ${value.candidate_limit ?? '?'}`;
}

export const TemplateSearchPanel: React.FC<Props> = props => {
  const { spec, target, targetLabel, prompt, setPrompt, search, candidates, selectedId, candidateRegion, onSelect, onSearch } = props;
  return <section className="space-y-3 rounded-xl border border-slate-200 p-3">
    <h3 className="font-semibold text-sm">查找参考卷</h3>
    <p className="text-xs text-slate-600">{spec.textbook || '尚未选择教材'} · {spec.grade_label} · {spec.subject_label} · {spec.module || '册次未设置'} · {targetLabel}</p>
    {!spec.material_id && <p className="text-xs text-amber-800">先在第一步选择教材版本，检索才会绑定到教材 ID。</p>}
    <label className="block text-xs">补充检索提示（改后点击新一轮搜索）<textarea value={prompt} onChange={event => setPrompt(event.target.value)} rows={2} className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm" /></label>
    <div className="flex flex-wrap gap-2">
      <button type="button" onClick={onSearch} disabled={!target || !spec.material_id || !spec.module || search.blocksNewSearch || search.isRestoring || !!search.pending || search.busy} className="rounded-lg bg-indigo-700 px-3 py-2 text-xs font-semibold text-white disabled:opacity-40">{search.isRestoring ? '正在恢复搜索任务…' : search.busy ? '正在提交…' : '开始新一轮搜索'}</button>
      {search.isActive && <button type="button" onClick={() => void search.cancel()} disabled={search.busy} className="rounded-lg border border-rose-300 px-3 py-2 text-xs text-rose-800 disabled:opacity-40">取消搜索</button>}
      {search.pending && <button type="button" onClick={() => void search.reconcile()} disabled={search.busy} className="rounded-lg border border-amber-300 px-3 py-2 text-xs text-amber-900 disabled:opacity-40">对账同一搜索请求</button>}
      {search.jobId && <button type="button" onClick={() => void search.refresh()} disabled={search.busy} className="rounded-lg border border-slate-300 px-3 py-2 text-xs disabled:opacity-40">重新读取任务</button>}
    </div>
    {!spec.module && <p className="text-xs text-amber-800">当前教材未提供册次；检索请求需要明确教材册次。</p>}
    {search.job && <div role="status" className="rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
      <p>搜索任务 {search.job.job_id} · {STATUS[search.job.status] || search.job.status}{progressText(search.job) ? ` · 服务端计数 ${progressText(search.job)}` : ''}</p>
      {search.job.status === 'RECONCILING' && <p className="mt-1">外部执行结果尚在对账；页面只读取状态，不会重新提交搜索。</p>}
      {search.job.error && <p className="mt-1 text-rose-700">{search.job.error}</p>}
      {(search.job.status === 'TIMED_OUT' || /timeout|超时/i.test(search.job.error || '')) && <p className="mt-1 text-amber-800">检索超时；请先读取最终任务状态，再决定是否修改提示词发起新一轮。</p>}
      {search.pollError && <p className="mt-1 text-amber-800">状态读取失败：{search.pollError}；外部结果尚未确认。</p>}
      {templateSearchUsage(search.job) && <p className="mt-1">搜索服务报告用量：{templateSearchUsage(search.job)}</p>}
      {(['COMPLETED', 'SUCCEEDED', 'NO_RESULTS'].includes(search.job.status) && candidates.length === 0) && <p className="mt-1">无完整可预览候选；可调整提示词后发起新一轮或上传原件。</p>}
      {search.job.status === 'UNKNOWN' && <p>外部执行结果未知；请先重新读取任务状态，状态未明确前不能启动新搜索。</p>}
      {candidates.map(item => <button key={item.template_id} type="button" onClick={() => onSelect(item.template_id)} className={`mt-2 mr-2 rounded-lg border px-3 py-2 text-left ${selectedId === item.template_id ? 'border-indigo-600 bg-indigo-50' : 'border-slate-300 bg-white'}`}>
        <span className="block text-xs font-semibold">{item.structure.title || item.source?.title || item.file_refs[0]?.filename || '参考卷'}</span>
        <span className="block text-[11px] text-slate-500">{candidateRegion(item) || '原卷地区未知'}{item.complete ? ' · 原件完整' : ' · 不完整'}</span>
      </button>)}
    </div>}
    {search.error && <p role="alert" className="text-xs text-rose-700">{search.error}</p>}
  </section>;
};
