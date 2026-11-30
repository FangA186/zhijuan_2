import type { DraftPaper } from '../../types/draftPaper';
import type { PreviewAnnotations } from './usePreviewAnnotations';
import { useEffect, useState } from 'react';
import { ExternalLink, Minus, Plus } from 'lucide-react';
import { api } from '../../lib/api';
import type { WorkbenchFile } from '../../types/conversation';
import { FinalizeDocument } from './FinalizeDocument';
import { finalizeState, type FinalLayoutMode } from './finalizeState';

type View = 'preview' | 'final';
type PreviewFormat = 'word' | 'pdf';

export function FinalizePreview({ sessionId, mode, state, inspection, onFiles, annotations, paper, readOnly, onEditPaper, onUseStandardLayout, canSwitchStandard, files }: {
  source?: WorkbenchFile; sessionId: string; annotations: PreviewAnnotations; paper: DraftPaper; readOnly: boolean;
  mode: FinalLayoutMode; state: ReturnType<typeof finalizeState>; inspection: number; onFiles: () => void;
  onEditPaper?: () => void; onUseStandardLayout?: () => void; canSwitchStandard?: boolean; files?: WorkbenchFile[];
}) {
  const previews = mode === 'reference' && state.currentInputs ? state.job?.previews || [] : [];
  const docx = previews.find(p => p.format === 'docx')?.url ?? (mode !== 'reference' && state.layoutApplied ? state.standardPreview?.download_url : undefined) ?? undefined;
  const pdf = previews.find(p => p.format === 'pdf')?.url ?? (mode === 'pdf' && state.pdfPreview ? state.pdfPreview.download_url : undefined) ?? undefined;
  const finalDocx = state.artifacts.find(a => a.kind === 'student_docx' && a.status === 'READY')?.download_url ?? undefined;
  const finalPdf = state.artifacts.find(a => a.kind === 'student_pdf' && a.status === 'READY')?.download_url ?? undefined;
  const draftUrl = !docx && paper.content ? api.draftWordPreviewUrl(sessionId, paper.content.revision)
    + '&scoring_revision=' + (paper.scoring?.revision ?? 0) + '&header_revision=' + (paper.spec.paper_header?.revision ?? 0)
    + '&binding_revision=' + (paper.layout?.selected?.binding_revision ?? 0)
    + '&layout_revision=' + (paper.layout_override?.layout_revision ?? 0) : undefined;
  const preferred: View = finalDocx || finalPdf ? 'final' : 'preview';
  const [selectedView, setView] = useState<View>(preferred);
  const [zoom, setZoom] = useState(1);
  const view: View = annotations.enabled && selectedView === 'final' && !finalDocx ? 'preview' : selectedView;
  const [actualSize, setActualSize] = useState(false);
  const formatKey = `finalize-format:${sessionId}`;
  const [format, setFormat] = useState<PreviewFormat>(() => sessionStorage.getItem(formatKey) === 'pdf' ? 'pdf' : 'word');
  useEffect(() => { sessionStorage.setItem(formatKey, format); }, [format, formatKey]);
  useEffect(() => { setView(preferred); setZoom(1); setActualSize(false); }, [preferred, state.job?.job_id, mode, finalDocx]);
  useEffect(() => {
    if (!inspection) return;
    setView('preview');
    requestAnimationFrame(() => document.getElementById('final-preview-toolbar')?.scrollIntoView({ block: 'start' }));
  }, [inspection]);

  const previewWord = docx || draftUrl;
  const showingDraft = view === 'preview' && !!draftUrl && format === 'word';
  const selectTab = (next: View) => { annotations.setEnabled(false); setView(next); setZoom(1); setActualSize(false); };
  const tabs = [
    { id: 'preview' as const, title: draftUrl && (!pdf || showingDraft) ? '当前初稿' : '新版预览', available: !!(previewWord || pdf) },
    ...(finalDocx || finalPdf ? [{ id: 'final' as const, title: '定稿文件', available: true }] : []),
  ];
  const showFormatToggle = (view === 'preview' && !!previewWord && !!pdf) || (view === 'final' && !!finalDocx && !!finalPdf);
  const useWord = view === 'final'
    ? (format === 'word' ? !!finalDocx : !finalPdf)
    : (format === 'word' ? !!previewWord : !pdf);
  const url = view === 'final' ? (useWord ? finalDocx : finalPdf) : (useWord ? previewWord : pdf);
  const kind: 'docx' | 'pdf' = useWord ? 'docx' : 'pdf';
  const canAnnotate = kind === 'docx' && !!url;
  useEffect(() => { annotations.setSource(canAnnotate ? url! : ''); }, [url, canAnnotate]);
  const label = view === 'final' ? `已确认的学生试卷 · ${kind === 'docx' ? 'Word' : 'PDF'}` : showingDraft ? `当前初稿 · v${paper.content?.revision}` : `新版 ${kind === 'docx' ? 'Word' : 'PDF'} 预览`;

  return <section className="final-preview-panel" aria-label="试卷预览">
    <div id="final-preview-toolbar" className="final-preview-toolbar">
      <div className="final-preview-left">
        <span className="final-preview-badge">{label}</span>
        {tabs.length > 1 && <div className="final-preview-tabs" role="tablist" aria-label="切换版本">
          {tabs.map(t => <button type="button" key={t.id} role="tab" data-view={t.id} aria-controls="final-document-panel"
            aria-selected={view === t.id} disabled={!t.available} onClick={() => selectTab(t.id)}>{t.title}</button>)}
        </div>}
      </div>
      <div className="final-preview-tools">
        <button type="button" className={`final-annotate-btn${annotations.enabled ? ' is-active' : ''}`}
          aria-pressed={annotations.enabled}
          disabled={!annotations.enabled && (readOnly || (!docx && !draftUrl && !finalDocx) || annotations.notes.length >= 8)}
          onClick={() => annotations.setEnabled(!annotations.enabled)}>
          {annotations.enabled ? '退出标注' : '在试卷上标注'}
        </button>
        {showFormatToggle && <div className="final-format-toggle" role="group" aria-label="文件格式">
          {(['word', 'pdf'] as const).map(item => <button key={item} type="button" aria-pressed={format === item}
            className={format === item ? 'is-active' : ''} onClick={() => setFormat(item)}>{item === 'word' ? 'Word' : 'PDF'}</button>)}
        </div>}
        {kind === 'docx' && <>
          <button type="button" className="final-size-mode" onClick={() => { setActualSize(v => !v); setZoom(1); }}>{actualSize ? '适合宽度' : '实际大小'}</button>
          <button type="button" aria-label="缩小预览" disabled={zoom <= .6} onClick={() => setZoom(z => Math.max(.6, z - .1))}><Minus size={15} /></button>
          <span>{actualSize ? '' : '适宽 '}{Math.round(zoom * 100)}%</span>
          <button type="button" aria-label="放大预览" disabled={zoom >= 3} onClick={() => setZoom(z => Math.min(3, z + .1))}><Plus size={15} /></button>
        </>}
        {url && <a href={api.resolveTemplateUrl(url)} target="_blank" rel="noreferrer" aria-label="在新窗口打开当前文件"><ExternalLink size={16} /></a>}
      </div>
      <button type="button" className="final-mobile-action" onClick={() => state.step === 3 ? onFiles() : document.getElementById(`final-step-${state.step}`)?.scrollIntoView({ block: 'start' })}>
        {state.step === 2 ? '返回核对并定稿' : state.step === 3 ? '返回文件下载' : '返回版式准备'}
      </button>
    </div>
    {annotations.enabled && <div className="final-annotate-banner">点击试卷文字或拖框添加批注，完成后在右侧发送修改要求。</div>}
    <FinalizeDocument annotations={canAnnotate ? annotations : undefined} paper={paper} readOnly={readOnly} key={url || view} url={url} kind={kind} label={label} zoom={zoom} actualSize={actualSize}
      onEditPaper={onEditPaper} onUseStandardLayout={onUseStandardLayout} canSwitchStandard={canSwitchStandard} files={files} />
    {view === 'preview' && (docx || pdf) && <div className="final-preview-links">{docx && <a href={api.resolveTemplateUrl(docx)} target="_blank" rel="noreferrer">打开 Word 预览</a>}{pdf && <a href={api.resolveTemplateUrl(pdf)} target="_blank" rel="noreferrer">打开 PDF 核对分页</a>}</div>}
  </section>;
}
