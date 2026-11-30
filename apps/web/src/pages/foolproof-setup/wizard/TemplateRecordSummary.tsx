import React from 'react';
import type { TemplateRecord } from '../../../types/regionalTemplate';
import type { TemplateParseJob } from '../../../types/templateDocument';

interface Props {
  template: TemplateRecord; latestParseJob: TemplateParseJob | null; confirmed: boolean; canUse: boolean;
  hasDraft: boolean | null; busy: boolean; unknown: boolean; onOpen: () => void; onReparse: () => void;
}

export const TemplateRecordSummary: React.FC<Props> = ({ template, latestParseJob, confirmed, canUse, hasDraft, busy, unknown, onOpen, onReparse }) => <section className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4">
  <div className="flex flex-wrap items-start justify-between gap-3"><div className="min-w-0"><h3 className="break-words text-sm font-bold text-slate-900">{template.structure.title || template.file_refs[0]?.filename || '参考试卷'}</h3>
    <p className="mt-1 text-xs text-slate-600">{template.file_refs.length} 个原件 · {template.structure.sections.length} 个大题 · {template.complete ? '原件完整性通过' : '仍有完整性或结构待核项'}</p></div>
    <span className={`rounded-full px-2 py-1 text-[10px] font-bold ${confirmed ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-900'}`}>{confirmed ? '已确认版本' : '未确认草稿'}</span></div>
  {!!template.review_items.length && <ul className="mt-3 list-disc rounded-lg bg-amber-50 p-2 pl-6 text-xs text-amber-900">{template.review_items.map((item, index) => <li key={index}>{item}</li>)}</ul>}
  {latestParseJob?.status === 'FAILED' && <p role="status" className="mt-2 text-xs text-rose-800">解析失败：{latestParseJob.error || latestParseJob.error_code || '原件和已保存草稿仍可查看。'}</p>}
  {latestParseJob?.proposal_available && <p role="status" className="mt-2 text-xs text-amber-900">发现一份迟到的解析结果；可打开原件和草稿，再由教师明确决定是否采用。</p>}
  <div className="mt-3 flex flex-wrap gap-2">
    <button type="button" onClick={onOpen} disabled={hasDraft !== true} className="rounded-lg bg-indigo-700 px-3 py-2 text-xs font-semibold text-white disabled:bg-slate-300">
      {hasDraft === null ? '正在读取草稿…' : hasDraft ? '查看原件与已有草稿' : '尚无可查看草稿'}
    </button>
    {(confirmed || hasDraft === false || template.parse_status === 'FAILED' || latestParseJob?.status === 'FAILED') && <button type="button" onClick={onReparse} disabled={!canUse || busy} className="rounded-lg border border-indigo-300 bg-white px-3 py-2 text-xs font-semibold text-indigo-700 disabled:opacity-40">
      {busy ? '正在发起AI解析…' : unknown ? '重试同一解析请求并核对结果' : '主动重新解析'}
    </button>}
  </div>
  {!canUse && <p className="mt-2 text-xs text-rose-700">当前地区、教材或用途与模板不一致，不能确认模板。</p>}
</section>;
