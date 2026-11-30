import type { DraftPaper } from '../types/draftPaper';
import type { PreviewFormat } from './draftPreview';
import { waitForPreview } from './draftPreview';

type PreviewApi = {
  getWorkbenchSession(id: string): Promise<{ version: number }>;
  getDraftPaper(id: string): Promise<DraftPaper>;
  rebuildDraftLayout(id: string, version: number, jobId: string, key: string): Promise<DraftPaper>;
  prepareDraftLayout(id: string, version: number, key: string, outputFormat?: 'word' | 'word_pdf'): Promise<DraftPaper>;
  buildDraftArtifacts(id: string, version: number, kinds: string[], confirmation: null,
    model: boolean, key: string, pdfLayout: boolean): Promise<DraftPaper>;
};
export type PrintFile = { kind: string; download_url: string; content_revision: number };
type PreviewResult = { paper: DraftPaper; file: PrintFile | null };

export async function referencePrintPreview(api: PreviewApi, id: string, format: PreviewFormat,
  pdfReference: boolean, key: string, pause = () => new Promise<void>(resolve => setTimeout(resolve, 1500))) {
  // Read the version immediately before admission; never replay a conflict blindly.
  const snapshot = await api.getWorkbenchSession(id);
  const before = await api.getDraftPaper(id);
  if (!before.content) throw new Error('请先生成试卷内容。');
  const revision = before.content.revision;
  if (pdfReference) {
    const created = await api.buildDraftArtifacts(id, snapshot.version, ['student_docx', 'student_pdf'], null, false, key, true);
    const file = created.artifacts.find(item => item.kind === 'student_' + format
      && !before.artifacts.some(old => old.artifact_id === item.artifact_id));
    if (!file) throw new Error('未找到本次原卷版式文件，请重新读取工作台状态。');
    const paper = await waitForPreview(created, file.artifact_id, () => api.getDraftPaper(id), pause);
    const ready = paper.artifacts.find(item => item.artifact_id === file.artifact_id)!;
    return { paper, file: { kind: ready.kind, download_url: ready.download_url!, content_revision: revision } };
  }
  const source = (before.spec.layout_preferences as { source?: string } | undefined)?.source;
  if (source !== 'reference_major_layout_v1') throw new Error('缺少可用的原卷版式，请回到考试设置核对参考卷。');
  if (format === 'docx') return inplaceWordPreview(api, id, key, pause);
  const prior = before.layout?.job;
  const readyPdf = (job: NonNullable<DraftPaper['layout']>['job']) =>
    job?.content_revision === revision && job.teacher_confirmable
      ? job.previews.find(item => item.format === 'pdf') : undefined;
  const priorFile = readyPdf(prior ?? null);
  if (priorFile) return { paper: before, file: { kind: 'student_pdf', download_url: priorFile.url, content_revision: revision } };
  if (prior?.content_revision === revision && ['PAUSED', 'RECONCILING', 'QUEUED', 'RUNNING'].includes(prior.status))
    return { paper: before, file: null };
  let paper = prior?.rebuild_available && prior.content_revision === revision
    ? await api.rebuildDraftLayout(id, snapshot.version, prior.job_id, key)
    : await api.prepareDraftLayout(id, snapshot.version, key);
  const jobId = paper.layout?.job?.job_id;
  if (!jobId) throw new Error('原卷排版任务未创建，请重新读取工作台状态。');
  for (let count = 0; count < 240; count++) {
    const job = paper.layout?.job;
    if (paper.content?.revision !== revision || job?.job_id !== jobId || job.content_revision !== revision)
      throw new Error('试卷或排版任务已变化，请重新生成预览。');
    const preview = readyPdf(job);
    if (preview) return { paper, file: { kind: 'student_pdf', download_url: preview.url, content_revision: revision } };
    if (job.status === 'PAUSED') return { paper, file: null };
    if (['FAILED', 'RECONCILING', 'CANCELLED', 'COMPLETED'].includes(job.status))
      throw new Error(job.error || '当前 PDF 预览不可用，请核对版式检查结果。');
    await pause(); paper = await api.getDraftPaper(id);
  }
  throw new Error('原卷排版仍在处理中，请稍后重新读取工作台状态；不会自动重发。');
}

/** Word-only in-place replacement: trusted server rewrite, no PDF and no AI review. */
async function inplaceWordPreview(api: PreviewApi, id: string, key: string,
  pause: () => Promise<void>): Promise<PreviewResult> {
  const snapshot = await api.getWorkbenchSession(id);
  const before = await api.getDraftPaper(id);
  if (!before.content) throw new Error('请先生成试卷内容。');
  const revision = before.content.revision;
  const prior = before.layout?.job;
  const headerRevision = (before.spec as {paper_header?: {revision?: number}} | undefined)
    ?.paper_header?.revision ?? null;
  const priorReady = prior?.format === 'word' && prior.word_only && prior.status === 'COMPLETED'
    && prior.renderer_current && prior.content_revision === revision
    && (prior.header_revision ?? null) === headerRevision
    && prior.quality?.checks_id === 'word_only';
  if (priorReady) {
    const ready = prior?.previews.find(item => item.format === 'docx');
    if (ready) return { paper: before, file: { kind: 'student_docx', download_url: ready.url, content_revision: revision } };
  }
  let paper = await api.prepareDraftLayout(id, snapshot.version, key, 'word');
  const jobId = paper.layout?.job?.job_id;
  if (!jobId) throw new Error('原卷排版任务未创建，请重新读取工作台状态。');
  for (let count = 0; count < 240; count++) {
    const job = paper.layout?.job;
    if (paper.content?.revision !== revision || job?.job_id !== jobId || job.content_revision !== revision)
      throw new Error('试卷或排版任务已变化，请重新生成预览。');
    if (['FAILED', 'RECONCILING', 'CANCELLED'].includes(job.status))
      throw new Error(job.error || '原位换题未完成，请核对任务状态；未改用整卷重建。');
    if (job.status === 'PAUSED') return { paper, file: null };
    if (job.status === 'COMPLETED') {
      if (job.quality?.checks_id !== 'word_only' || job.quality?.status !== 'REVIEW')
        throw new Error('Word预览未按原位换题生成，请核对任务记录。');
      if (!job.renderer_current) throw new Error('Word排版版本已过期，请重新生成预览。');
      const preview = job.previews.find(item => item.format === 'docx');
      if (!preview) throw new Error('Word预览尚未生成，请查看任务记录。');
      return { paper, file: { kind: 'student_docx', download_url: preview.url, content_revision: revision } };
    }
    await pause(); paper = await api.getDraftPaper(id);
  }
  throw new Error('原位换题仍在处理中，请稍后重新读取工作台状态；不会自动重发。');
}
