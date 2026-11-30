import React, { useEffect, useState } from 'react';
import type { TemplateParseJob } from '../../../types/templateDocument';
import { TEMPLATE_PARSE_STEPS, templateParseProgress, templateParseStage, templateParseUsage } from '../../../lib/templateParseDisplay';

interface Props {
  job: TemplateParseJob | null; reconciling: boolean;
  onCancel: () => void; onReconcile: () => void;
}
export const TemplateParseProgress: React.FC<Props> = ({ job, reconciling, onCancel, onReconcile }) => {
  const [now, setNow] = useState(Date.now);
  const progress = templateParseProgress(job, now);
  useEffect(() => {
    if (!progress.active) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [progress.active, job?.job_id]);
  const reconcilingJob = job?.status === 'RECONCILING';
  return <div className="flex min-h-full items-center justify-center p-4 sm:p-8">
    <section aria-label="参考卷解析进度" className="w-full max-w-lg rounded-2xl border border-indigo-100 bg-white p-5 shadow-sm sm:p-7">
      <h2 className="text-lg font-bold text-slate-900">{reconcilingJob ? '正在核实解析结果' : '正在解析参考卷'}</h2>
      <p role="status" className="mt-2 text-sm font-medium text-indigo-700">{templateParseStage(job?.stage || job?.status)}</p>
      <div className="mt-5 flex flex-wrap justify-between gap-2 text-xs text-slate-600">
        <span>{progress.index === null ? '等待任务状态更新' : `已完成 ${progress.index} / 4 个阶段`}</span>
        <span>已等待：{progress.elapsed}</span>
      </div>
      <progress aria-label="已完成的解析阶段" max={4} value={progress.index ?? undefined} className="mt-2 h-2 w-full accent-indigo-600" />
      <ol className="mt-4 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
        {TEMPLATE_PARSE_STEPS.map((label, index) => <li key={label} aria-current={progress.index === index ? 'step' : undefined} className={`rounded-lg border px-2 py-3 ${progress.index !== null && index < progress.index ? 'border-emerald-200 bg-emerald-50 text-emerald-800' : progress.index === index ? 'border-indigo-300 bg-indigo-50 font-semibold text-indigo-800' : 'border-slate-100 text-slate-500'}`}>
          <span className="mb-1 block">{progress.index !== null && index < progress.index ? '已完成' : progress.index === index ? '进行中' : '待处理'}</span>{label}
        </li>)}
      </ol>
      <p className="mt-4 text-xs leading-relaxed text-slate-500">AI 识别阶段会等待完整结果，暂时没有精确百分比。页面只查询这次任务的状态，不会重复发起解析。</p>
      {progress.seconds !== null && progress.seconds >= 300 && <p className="mt-3 text-xs text-amber-800">{reconcilingJob ? '核实时间较长，可点击下方按钮读取原有调用的结果。' : '等待时间较长，任务尚未返回最终结果。可取消解析，原件仍会保留。'}</p>}
      <p className="mt-3 text-xs text-slate-500">{templateParseUsage(job)}</p>
      {reconcilingJob ? <><p className="mt-3 text-xs text-amber-800">核对只读取已有调用结果，不会重新提交解析。</p><button type="button" onClick={onReconcile} disabled={reconciling} className="mt-5 rounded-lg border border-amber-400 px-4 py-2 text-sm text-amber-900 disabled:opacity-50">{reconciling ? '正在核对…' : '核对解析状态'}</button></>
        : <button type="button" onClick={onCancel} disabled={!job?.job_id} className="mt-5 rounded-lg border border-rose-300 px-4 py-2 text-sm text-rose-700 disabled:opacity-50">取消解析</button>}
    </section>
  </div>;
};
