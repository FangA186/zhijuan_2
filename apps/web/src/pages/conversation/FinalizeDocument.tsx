import { PreviewAnnotationLayer } from './PreviewAnnotationLayer';
import { PreviewFallbackPaper } from './PreviewFallbackPaper';
import type { PreviewAnnotations } from './usePreviewAnnotations';
import type { WorkbenchFile } from '../../types/conversation';
import type { DraftPaper } from '../../types/draftPaper';
import { detachLinkedPreviewStyles, applyExplicitCharacterColors, resolvePreviewThemeColors, mergeContinuousPreviewSections } from './docxPreviewStyles';
import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { FileText, LoaderCircle } from 'lucide-react';
import { api } from '../../lib/api';
import { normalizeResponseError } from '../../lib/publicError';

export function FinalizeDocument({ url, kind, label, zoom, actualSize, annotations, paper, readOnly, onEditPaper, onUseStandardLayout, canSwitchStandard, files }: {
  annotations?: PreviewAnnotations; paper?: DraftPaper; readOnly?: boolean; url?: string;
  kind: 'docx'|'pdf'|'image'; label: string; zoom: number; actualSize: boolean;
  onEditPaper?: () => void; onUseStandardLayout?: () => void; canSwitchStandard?: boolean; files?: WorkbenchFile[];
}) {
  const frame = useRef<HTMLDivElement>(null), host = useRef<HTMLDivElement>(null);
  const [loading, setLoading] = useState(false), [error, setError] = useState(''), [fit, setFit] = useState(1);
  const [retry, setRetry] = useState(0), [showTextFallback, setShowTextFallback] = useState(false);
  useEffect(() => { setShowTextFallback(false); }, [url, kind]);
  useEffect(() => {
    if (!url || kind !== 'docx' || !host.current) return;
    const controller = new AbortController(), mount = host.current;
    const content = document.createElement('div');
    mount.replaceChildren(content); setLoading(true); setError('');
    let observer: ResizeObserver | undefined;
    void (async () => {
      try {
        const response = await fetch(api.resolveTemplateUrl(url), { signal: controller.signal });
        if (!response.ok) throw new Error((await normalizeResponseError(response)).message);
        const buffer = await response.arrayBuffer();
        const { parseAsync, renderDocument } = await import('docx-preview');
        if (controller.signal.aborted) return;
        const options = { className: 'final-doc', inWrapper: true,
          renderAltChunks: false, ignoreFonts: true, useBase64URL: true, keepOrigin: true };
        const parsed = await parseAsync(buffer, options);
        resolvePreviewThemeColors(parsed);
        const styles = parsed.stylesPart?.styles || [];
        detachLinkedPreviewStyles(styles);
        const nodes = await renderDocument(parsed, options);
        if (controller.signal.aborted) return;
        content.replaceChildren(...nodes);
        applyExplicitCharacterColors(content, styles);
        mergeContinuousPreviewSections(content, parsed);
        if (controller.signal.aborted) return;
        const resize = () => {
          const page = content.querySelector<HTMLElement>('section.final-doc');
          if (page && frame.current) setFit(Math.min(1, (frame.current.clientWidth - 32) / page.offsetWidth));
        };
        resize(); observer = new ResizeObserver(resize); if (frame.current) observer.observe(frame.current);
      } catch (cause) {
        if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : '预览加载失败');
      } finally { if (!controller.signal.aborted) setLoading(false); }
    })();
    return () => { controller.abort(); observer?.disconnect(); content.remove(); };
  }, [url, kind, retry]);
  return <div id="final-document-panel" role="tabpanel" className="final-document" ref={frame} aria-label={label}>
    {!url && <div className="final-preview-empty"><FileText size={36} /><strong>新版预览尚未生成</strong><p>请先完成第 1 步，随后查看新版预览。</p></div>}
    {loading && <div className="final-preview-loading" role="status"><LoaderCircle size={20} className="final-spin" />正在读取真实文件…</div>}
    {error && (showTextFallback && paper?.content
      ? <PreviewFallbackPaper paper={paper} files={files} onBack={() => setShowTextFallback(false)} />
      : <div className="final-preview-empty" role="alert"><p>{error}</p>
          <div className="flex flex-wrap justify-center gap-2">
            <button type="button" onClick={() => setRetry(n => n + 1)}>重新读取预览</button>
            {paper?.content && <button type="button" onClick={() => setShowTextFallback(true)}>查看当前题面</button>}
            {onEditPaper && <button type="button" onClick={onEditPaper}>去初稿修改</button>}
            {canSwitchStandard && onUseStandardLayout && !readOnly && <button type="button" onClick={onUseStandardLayout}>改用标准试卷版式</button>}
          </div>
        </div>)}
    {url && kind === 'docx' && !showTextFallback && <div ref={host} className="final-document-surface" style={{ '--document-scale': (actualSize ? 1 : fit) * zoom } as CSSProperties} />}
    {url && annotations && paper && kind === 'docx' && <PreviewAnnotationLayer host={host} source={url} annotations={annotations} paper={paper} disabled={!!readOnly} ready={!loading && !error} />}
    {url && kind === 'pdf' && <iframe title={label} src={api.resolveTemplateUrl(url) + '#toolbar=0&view=FitH'} />}
    {url && kind === 'image' && <img alt={label} src={api.resolveTemplateUrl(url)} />}
  </div>;
}
