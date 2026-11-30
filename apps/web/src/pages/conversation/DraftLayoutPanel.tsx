import { draftLayoutSummary } from '../../lib/draftLayout';
import { api } from '../../lib/api';
import type { DraftPaper } from '../../types/draftPaper';
import { hasSeparateAnswerSheet } from '../../types/paperSetup';
import type { useDraftPaper } from './useDraftPaper';

export function DraftLayoutPanel({paper, draft}: {paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>}) {
  const summary = draftLayoutSummary(paper.spec);
  const selected = paper.layout?.selected;
  const job = paper.layout?.job;
  const adopted = !!job && selected?.source_job_id === job.job_id && !selected.stale;
  const running = job && ['QUEUED', 'RUNNING', 'RECONCILING'].includes(job.status);
  const qualityPass = job?.quality?.status === 'PASS';
  const previewMatchesContent = job?.content_revision === paper.content?.revision;
  const ready = job?.teacher_confirmable === true && job.content_revision === paper.content?.revision;
  if (draft.pdfReference) return <section className="space-y-3 p-4 text-sm" aria-label="参考PDF版式">
    <h3 className="font-semibold">参考 PDF 版式</h3>
    <p>按原卷纸张、分栏和卷头排入当前题目，到“定稿下载”核对分页。</p>
    <button type="button" disabled={draft.readOnly || draft.busy || !paper.content}
      onClick={() => void draft.preparePdfLayout()} className="rounded-lg border px-3 py-2">生成 PDF 版式预览</button>
    {draft.error && <p role="alert">{draft.error}</p>}
  </section>;
  return <section aria-label="参考Word版式" className="space-y-3 rounded-xl border border-zinc-200 bg-white p-4 text-sm">
    <h3 className="font-semibold">参考 Word 版式</h3>
    <p className="text-zinc-600">保留原卷主要框架，使用当前题目和答案。Word 保留原字体声明；PDF 由服务器字库渲染。先核对预览，再采用并重新定稿。</p>
    {!selected && summary.pending?.length ? <p className="text-amber-800">{summary.pending.join("；")}</p> : null}
    {selected && <p>已采用{selected.strategy === 'standard_draft_v1' ? '标准' : '参考卷'}版式 v{selected.layout_revision} · 内容 v{selected.content_revision}
      {selected.stale ? ' · 内容已改变，需重新核对版式' : ''}</p>}
    <button type="button" disabled={draft.readOnly || draft.busy || !!running || !paper.content}
      onClick={() => void draft.prepareLayout()} className="rounded-lg border px-3 py-2 disabled:opacity-40">
      {running ? '版式处理中…' : '读取原 Word 并生成版式预览'}
    </button>
    {job?.status === 'RECONCILING' && <p role="status">原运行结果待核对，未自动重发。内容仍保留。</p>}
    {job && !previewMatchesContent && <p className="text-amber-800">内容已更新，旧预览已过期；请以当前版本重新生成的初稿或定稿文件为准。</p>}
    {job?.quality && previewMatchesContent && <p role={qualityPass ? 'status' : 'alert'} className={qualityPass ? 'text-zinc-600' : 'text-amber-800'}>
      {qualityPass ? `PDF文件检查通过：参考卷 ${job.quality.source_pages} 页，新卷 ${job.quality.output_pages} 页；仍需核对实际版面。`
        : `版式尚不能采用：${job.quality.issues.join('；')}`}
    </p>}
    {!!job?.quality?.warnings?.length && previewMatchesContent &&
      <p className="text-zinc-600" role="status">{job.quality.warnings.join('；')}</p>}
    {job?.error && !ready && <p role="alert" className="text-red-700">{selected?.strategy === 'standard_draft_v1' ? '当前已选标准排版；先前参考版式准备结果：' : ''}{job.error}</p>}
    {job?.rebuild_available && <div className="space-y-2">
      {job.status === 'COMPLETED' && job.renderer_current !== true && <p className="text-amber-800">排版器已更新，请刷新预览后再采用。</p>}
      <button type="button" disabled={draft.readOnly || draft.busy || job.content_revision !== paper.content?.revision}
        onClick={() => void draft.rebuildLayout(job.job_id)} className="rounded-lg border px-3 py-2 disabled:opacity-40">
        刷新版式预览（不重新调用模型）
      </button>
    </div>}
    {ready && <>
      {!adopted && <p className="text-amber-800">本次新 Word 请使用下面的预览链接。下方定稿文件仍属于此前已采用的版式。</p>}
      <div className="flex flex-wrap gap-3">{job.previews.map(item => <a key={item.format}
        href={api.resolveTemplateUrl(item.url)} target="_blank" rel="noreferrer" className="text-emerald-800 underline">
        查看版式预览 {item.format.toUpperCase()}
      </a>)}</div>
      <button type="button" disabled={draft.readOnly || draft.busy || adopted || !qualityPass}
        onClick={() => void draft.adoptLayout(job.job_id)} className="rounded-lg bg-zinc-900 px-3 py-2 text-white disabled:opacity-40">
        {adopted ? '已采用此版式' : '采用此版式'}
      </button>
      <p className="text-xs text-zinc-500">采用后请重新确认，再生成定稿文件。旧确认和旧下载会过期，题目、答案及历史文件保留。</p>
    </>}
    <details>
      <summary className="cursor-pointer text-zinc-600">其他排版选择</summary>
      <p className="my-2 text-xs text-zinc-500">标准排版不保留原卷框架。明确选择后会创建新版本并使旧确认过期。</p>
      <button type="button" disabled={draft.readOnly || draft.busy || !!running}
        onClick={() => void draft.selectStandardLayout()} className="rounded-lg border px-3 py-2 disabled:opacity-40">
        明确改用标准排版
      </button>
    </details>
    {hasSeparateAnswerSheet(paper.spec.paper_delivery?.mode) &&
      <p className="text-xs text-zinc-500">学生卷使用所选版式；答题卡和教师答案使用各自的 A4 单栏排版。</p>}
    {draft.error && <p role="alert" className="text-red-700">{draft.error}</p>}
    {draft.readOnly && <p className="text-zinc-500">当前为只读角色；由教师准备和采用版式。</p>}
  </section>;
}
