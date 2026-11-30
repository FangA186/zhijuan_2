import { useRef, useState } from 'react';
import { FileText, FileDown } from 'lucide-react';
import { PrintLayoutReview } from './PrintLayoutReview';
import { DraftLayoutAiPanel } from './DraftLayoutAiPanel';
import { api } from '../../lib/api';
import { downloadPreview, type PreviewFormat } from '../../lib/draftPreview';
import { normalizeResponseError } from '../../lib/publicError';
import type { DraftPaper } from '../../types/draftPaper';
import type { PrintFile } from '../../lib/referencePrintPreview';
import type { useDraftPaper } from './useDraftPaper';

export function DraftPrintPreview({ paper, draft }: { paper: DraftPaper; draft: ReturnType<typeof useDraftPaper> }) {
  const [format, setFormat] = useState<PreviewFormat | null>(null);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [attemptedFormat, setAttemptedFormat] = useState<PreviewFormat | null>(null);
  const locked = useRef(false);
  const wordSource = (paper.spec?.layout_preferences as { source?: string } | undefined)?.source === 'reference_major_layout_v1';
  const job = paper.layout?.job;
  const review = job?.visual_review;
  const paused = review?.status === 'PAUSED' && job?.content_revision === paper.content?.revision;
  const reason = !paper.content ? '请先生成试卷内容。' : '';
  const pdfReason = draft.readOnly ? '请由教师生成 PDF。'
    : paused ? '请先确认是否继续排版复核。'
    : review?.status === 'UNKNOWN' ? '复核结果待核对，请刷新状态。'
    : draft.busy && !format ? '当前任务处理中，请完成后再生成。' : '';
  const failure = error || (attemptedFormat === 'pdf' ? draft.error : '');
  const download = async (artifact: PrintFile) => {
    if (!artifact.download_url) return;
    const ext = artifact.kind === 'student_pdf' ? 'pdf' : 'docx';
    await downloadPreview(api.resolveTemplateUrl(artifact.download_url),
      `${paper.content?.title || '试卷'}_初稿_v${artifact.content_revision}.${ext}`,
      ext === 'docx' ? async response => (await normalizeResponseError(response)).message : undefined);
    setMessage('已发起下载。');
  };
  const generate = async (choice: PreviewFormat) => {
    if (locked.current || reason || (choice === 'pdf' && (pdfReason || wordSource))) return;
    locked.current = true;
    setFormat(choice); setAttemptedFormat(choice); setError(''); setMessage('');
    try {
      const artifact = await draft.buildPreview(choice);
      if (artifact) await download(artifact);
    } catch (cause) { setError(cause instanceof Error ? cause.message : '下载失败，请重试。'); }
    finally { locked.current = false; setFormat(null); }
  };
  return <section className="space-y-4" aria-label="选择预览格式" aria-busy={!!format}>
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      {(['docx', 'pdf'] as const).map(choice => {
        const Icon = choice === 'docx' ? FileText : FileDown;
        const unavailable = choice === 'pdf' && wordSource;
        const disabled = !!reason || !!format || unavailable || (choice === 'pdf' && !!pdfReason);
        return <button key={choice} type="button" disabled={disabled} aria-disabled={disabled}
          onClick={() => void generate(choice)}
          className="flex min-h-24 items-center gap-3 rounded-xl border border-zinc-300 px-5 py-4 text-left hover:bg-zinc-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50">
          <Icon size={24} aria-hidden="true" />
          <span><strong className="block">{choice === 'docx' ? 'Word 预览' : 'PDF 预览'}</strong>
            <span className="text-sm">{choice === 'docx' ? '下载可编辑文档'
              : unavailable ? '暂不可用' : '下载打印文件'}</span></span>
        </button>;
      })}
    </div>
    <DraftLayoutAiPanel paper={paper} draft={draft} />
    <PrintLayoutReview job={job || null} disabled={draft.readOnly || draft.busy}
      wordOnly={wordSource} onContinue={draft.continueLayoutReview} onRefresh={draft.refresh} />
    {(reason || (!wordSource && pdfReason)) && <p className="text-sm" role="status">{reason || `PDF：${pdfReason}`}</p>}
    {(format || message) && <p role="status" className="text-sm">{format ? '正在生成…' : message}</p>}
    {failure && <p role="alert" className="text-sm text-red-700">{failure}</p>}
  </section>;
}
