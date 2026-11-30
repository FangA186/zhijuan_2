import { useRef, useState } from 'react';
import { Calculator, FileDown, FileText, Headphones, PencilLine, Sparkles } from 'lucide-react';
import { PrintLayoutReview } from './PrintLayoutReview';
import { ScoreAdjustDialog } from './ScoreAdjustDialog';
import { ListeningAudioEditorModal } from './ListeningAudioEditorModal';
import { api } from '../../lib/api';
import { formatScoreX100 } from '../../lib/scoring';
import { downloadPreview, PreviewDownloadError, type PreviewFormat } from '../../lib/draftPreview';
import { normalizeResponseError } from '../../lib/publicError';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { DraftPaper } from '../../types/draftPaper';
import type { PrintFile } from '../../lib/referencePrintPreview';
import type { useDraftPaper } from './useDraftPaper';

export function DraftWorkspaceTools({ snapshot, paper, draft, onEdit }: {
  snapshot?: WorkbenchSnapshot; paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>; onEdit?: () => void;
}) {
  const [format, setFormat] = useState<PreviewFormat | null>(null);
  const [scoreOpen, setScoreOpen] = useState(false);
  const [audioOpen, setAudioOpen] = useState(false);
  const [recognizing, setRecognizing] = useState(false);
  const [canAiRecognize, setCanAiRecognize] = useState(false);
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
  const busyNow = !!format || recognizing;

  const download = async (artifact: PrintFile, doneText = '已发起下载。') => {
    if (!artifact.download_url) return;
    const ext = artifact.kind === 'student_pdf' ? 'pdf' : 'docx';
    await downloadPreview(api.resolveTemplateUrl(artifact.download_url),
      `${paper.content?.title || '试卷'}_初稿_v${artifact.content_revision}.${ext}`,
      ext === 'docx' ? async response => {
        const normalized = await normalizeResponseError(response);
        return { message: normalized.message, code: normalized.code };
      } : undefined);
    setMessage(doneText);
  };

  const generate = async (choice: PreviewFormat) => {
    if (locked.current || reason || (choice === 'pdf' && (pdfReason || wordSource))) return;
    locked.current = true;
    setFormat(choice); setAttemptedFormat(choice); setError(''); setMessage(''); setCanAiRecognize(false);
    try {
      const artifact = await draft.buildPreview(choice);
      if (artifact) await download(artifact);
    } catch (cause) {
      if (choice === 'docx' && cause instanceof PreviewDownloadError && cause.code === 'TEMPLATE_LAYOUT_UNRECOGNIZED') {
        setCanAiRecognize(true);
      }
      setError(cause instanceof Error ? cause.message : '下载失败，请重试。');
    } finally { locked.current = false; setFormat(null); }
  };

  const recognizeAndDownload = async () => {
    if (locked.current || reason || draft.readOnly) return;
    locked.current = true;
    setRecognizing(true); setError(''); setMessage('');
    try {
      await draft.recognizeWordTemplateSlots();
      setCanAiRecognize(false);
      const artifact = await draft.buildPreview('docx');
      if (artifact) await download(artifact, '已识别模板结构并缓存，已发起下载。');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'AI 识别模板结构失败，请重试。');
    } finally { locked.current = false; setRecognizing(false); }
  };

  const appliedScore = paper.scoring?.revision && paper.scoring.status !== 'STALE'
    && paper.scoring.status !== 'NOT_APPLICABLE' && paper.scoring.content_revision === paper.content?.revision
    ? paper.scoring.calculation?.maximum_x100 ?? null : null;

  return <div className="draft-toolbar flex-wrap" aria-busy={busyNow}>
    <div className="flex flex-wrap items-center gap-2.5">
      {(['docx', 'pdf'] as const).map(choice => {
        const Icon = choice === 'docx' ? FileText : FileDown;
        const unavailable = choice === 'pdf' && wordSource;
        const disabled = !!reason || busyNow || unavailable || (choice === 'pdf' && !!pdfReason);
        return <button key={choice} type="button" disabled={disabled} aria-disabled={disabled}
          onClick={() => void generate(choice)}
          title={choice === 'docx' ? '下载可编辑 Word 文档' : unavailable ? '暂不可用' : pdfReason || '下载打印 PDF'}
          className="inline-flex items-center gap-2 rounded-lg border border-zinc-300 bg-white px-3.5 py-1.5 text-sm font-medium text-zinc-800 hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-50">
          <Icon size={16} aria-hidden="true" />
          <span>{choice === 'docx' ? 'Word 预览' : unavailable ? 'PDF 预览（暂不可用）' : 'PDF 预览'}</span>
        </button>;
      })}
      <button type="button" disabled={!!reason} onClick={() => setScoreOpen(true)}
        className="inline-flex items-center gap-2 rounded-lg border border-zinc-300 bg-white px-3.5 py-1.5 text-sm font-medium text-zinc-800 hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-50">
        <Calculator size={16} aria-hidden="true" />
        <span>调整分值{appliedScore !== null ? ` (${formatScoreX100(appliedScore)}分)` : ''}</span>
      </button>
      {snapshot && paper.content?.listening && <button type="button" disabled={!!reason} onClick={() => setAudioOpen(true)}
        className="inline-flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3.5 py-1.5 text-sm font-medium text-emerald-900 hover:bg-emerald-50 disabled:cursor-not-allowed disabled:opacity-50">
        <Headphones size={16} aria-hidden="true" />
        <span>{snapshot.files.some(f => f.audience === 'teacher_listening' && f.media_type === 'audio/mpeg') ? '听力音频 · 可试听' : '听力音频'}</span>
      </button>}
      {onEdit && <button type="button" disabled={!!reason} onClick={onEdit}
        className="inline-flex items-center gap-2 rounded-lg border border-zinc-300 bg-white px-3.5 py-1.5 text-sm font-medium text-zinc-800 hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-50">
        <PencilLine size={16} aria-hidden="true" />
        <span>{draft.selected.length ? '修改所选题目' : '修改整卷'}</span>
      </button>}
      {(busyNow || message) && <span role="status" className="text-xs text-emerald-700">{recognizing ? '正在识别模板结构…' : format ? '正在生成…' : message}</span>}
      {failure && <span role="alert" className="text-xs text-red-700">{failure}</span>}
      {canAiRecognize && !draft.readOnly && <button type="button" disabled={busyNow} onClick={() => void recognizeAndDownload()}
        className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-600 bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-800 hover:bg-emerald-100 disabled:cursor-not-allowed disabled:opacity-50">
        <Sparkles size={14} aria-hidden="true" />
        <span>用 AI 识别模板结构</span>
      </button>}
    </div>
    <PrintLayoutReview job={job || null} disabled={draft.readOnly || draft.busy}
      wordOnly={wordSource} onContinue={draft.continueLayoutReview} onRefresh={draft.refresh} />
    <span className="draft-toolbar-hint ml-auto">点击一道题，即可让 AI 帮你修改</span>
    <ScoreAdjustDialog open={scoreOpen} onClose={() => setScoreOpen(false)} paper={paper} draft={draft} />
    {snapshot && paper.content?.listening && (
      <ListeningAudioEditorModal open={audioOpen} snapshot={snapshot} paper={paper} allowDownload={false}
        onRefresh={draft.refresh} onClose={() => setAudioOpen(false)} />
    )}
  </div>;
}
