import { useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';

type Layout = NonNullable<WorkbenchSnapshot['reference_layout']>;

export function referenceLayoutStatus(item: Layout): string {
  if (item.status === 'DRAFT_ONLY_READY') return '原版式题区与配图绑定已校验，可用于生成学生卷；成卷仍需逐页核对。';
  if (['QUEUED', 'RUNNING'].includes(item.job_status || '') || item.status === 'PREPARING')
    return '系统正在识别参考卷版式，无需填写位置。';
  if (item.status === 'RENDERED') return '试卷已按参考版式排版。';
  if (item.status === 'LOCKED') return '参考版式已准备好。';
  if (item.status === 'REVIEW_REQUIRED') return '已提取参考版式候选，题区与配图的绑定仍待核对，暂不能按原版式出卷。';
  if (item.status === 'FAILED') return '参考卷版式处理失败，原件已保留，可重试。';
  if (item.status === 'STALE') return '试卷要求已变化，原版式暂不可用于出卷，需要系统重新处理。';
  return '参考卷内容已提取，但系统尚未完成原版式处理，暂不能按原版式出卷。无需手工标注位置。';
}

export function ReferenceLayoutCard({ snapshot, busy, onPrepare, onRender, onAdaptOverflow }: {
  snapshot: WorkbenchSnapshot; busy: boolean;
  onPrepare: (templateId: string) => Promise<void>;
  onRender: (layout: Layout) => Promise<void>;
  onAdaptOverflow: (layout: Layout) => Promise<void>;
}) {
  const item = snapshot.reference_layout;
  const [actionBusy, setActionBusy] = useState(false);
  const [actionError, setActionError] = useState(false);
  const run = (action: () => Promise<void>) => {
    setActionBusy(true); setActionError(false);
    void action().catch(() => setActionError(true)).finally(() => setActionBusy(false));
  };
  if (!item) {
    const original = snapshot.files.filter(file => file.kind === 'original').at(-1);
    const templateId = snapshot.structure?.template_id;
    if (!templateId || original?.template_id !== templateId || snapshot.native_layout) return null;
    return <section aria-label="参考卷排版状态" className="mt-3 rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs">
      <h3 className="font-semibold">参考卷排版</h3>
      <p className="mt-1 leading-relaxed">尚未建立可用于出卷的参考版式。已保存的结构与蓝图会保留，请先分析原卷版式。</p>
      <button type="button" disabled={busy || actionBusy} onClick={() => run(() => onPrepare(templateId))}
        className="mt-2 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 disabled:opacity-40">{actionBusy ? '正在提交版式分析…' : '分析参考卷版式'}</button>
      {actionError && <p role="alert" className="mt-2 text-rose-800">版式分析未能启动，原件已保留，请重试。</p>}
    </section>;
  }
  const overflow = item.fit_report?.overflow || [];
  const overflowRefs = [...new Set(overflow.map(row => row.question_id).filter((ref): ref is string => Boolean(ref)))];
  const adaptationActive = ['QUEUED', 'RUNNING', 'RECONCILING'].includes(item.adaptation?.status || '');
  const canAdapt = item.status === 'LOCKED' && overflowRefs.length > 0 && !adaptationActive
    && overflowRefs.every(ref => (item.adaptation_attempts?.[ref] || 0) < 2);
  return (
    <section aria-label="参考卷排版状态" className="mt-3 rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs">
      <h3 className="font-semibold text-zinc-900">参考卷排版</h3>
      <p className="mt-1 leading-relaxed text-zinc-600">{referenceLayoutStatus(item)}</p>
      {item.preview_asset_id && <a className="mt-2 inline-block underline"
        download="参考版式预览.pdf" href={`/v1/workbench/sessions/${encodeURIComponent(snapshot.session_id)}/reference-layout/preview/${encodeURIComponent(item.preview_asset_id)}`}>下载版式预览（待核对）</a>}
      {item.status === 'FAILED' && <button disabled={busy || actionBusy}
        onClick={() => run(() => onPrepare(item.template_id))}
        className="mt-2 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 disabled:opacity-40">重新处理版式</button>}
      {item.status === 'LOCKED' && !overflow.length && <button disabled={busy || actionBusy}
        onClick={() => run(() => onRender(item))}
        className="mt-2 rounded-lg bg-zinc-900 px-3 py-1.5 text-white disabled:opacity-40">生成排版文件</button>}
      {overflow.length > 0 && <p role="alert" className="mt-2 text-amber-900">部分题目超出参考卷的答题空间，尚未生成排版文件。</p>}
      {canAdapt && <button disabled={busy || actionBusy} onClick={() => run(() => onAdaptOverflow(item))}
        className="mt-2 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 disabled:opacity-40">自动调整超出部分</button>}
      {adaptationActive && <p role="status" className="mt-2 text-zinc-600">{item.adaptation?.status === 'RECONCILING'
        ? '正在核对上次调整结果，请勿重复操作。' : '系统正在调整超出部分…'}</p>}
      {(actionError || item.adaptation?.error) && <p role="alert" className="mt-2 text-rose-800">排版处理未成功，原件和已有题目已保留。请稍后重试。</p>}
      {(item.render_files || []).map(file => <a key={file.asset_id} className="mr-3 mt-3 inline-block break-all underline"
        href={`/v1/exams/templates/${encodeURIComponent(item.template_id)}/assets/${encodeURIComponent(file.asset_id)}`}>{file.filename}</a>)}
    </section>
  );
}
