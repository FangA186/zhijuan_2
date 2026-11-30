import { useRef, useState, type ChangeEvent, type CSSProperties } from 'react';
import { ArrowLeftRight, Eye, FileText, Library, Trash2, UploadCloud } from 'lucide-react';
import { gsap } from 'gsap';
import { Flip } from 'gsap/Flip';
import { useGSAP } from '@gsap/react';
import { formatFileSize } from '../../lib/fileSize';
import './referenceSourceStack.css';

gsap.registerPlugin(Flip, useGSAP);
const sources = ['library', 'upload'] as const;
type Source = typeof sources[number];
const labels: Record<Source, string> = { library: '参考库', upload: '本地上传' };

export function ReferenceSourceCard({ name, pending, canUpload, onLibrary, onFileChange, onPreview, onRemove }: {
  name?: string; pending?: File; canUpload: boolean; onLibrary: () => void;
  onFileChange: (event: ChangeEvent<HTMLInputElement>) => void; onPreview: () => void; onRemove: () => void;
}) {
  const [source, setSource] = useState<Source>('library');
  const root = useRef<HTMLElement>(null);
  const previous = useRef<ReturnType<typeof Flip.getState> | null>(null);
  const animation = useRef<gsap.core.Timeline | null>(null);
  const swap = () => {
    animation.current?.progress(1);
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches && root.current) {
      previous.current = Flip.getState(root.current.querySelectorAll('[data-source-card]'));
    }
    setSource(current => current === 'library' ? 'upload' : 'library');
  };
  useGSAP(() => {
    if (!previous.current) return;
    const state = previous.current;
    previous.current = null;
    const element = root.current!;
    const media = gsap.matchMedia();
    media.add('(prefers-reduced-motion: no-preference)', () => {
      element.dataset.sourceMotion = 'playing';
      animation.current = Flip.from(state, {
        targets: element.querySelectorAll('[data-source-card]'), scale: true,
        duration: 0.42, ease: 'power2.inOut',
        onComplete: () => { element.dataset.sourceMotion = 'idle'; },
      });
      return () => { element.dataset.sourceMotion = 'idle'; animation.current = null; };
    });
    return () => media.revert();
  }, { scope: root, dependencies: [source], revertOnUpdate: true });
  return <section ref={root} className="wb-material-card wb-reference-source-card" aria-labelledby="reference-source-heading"
    data-reference-source={source} data-source-motion="idle">
    <div className="wb-material-card-heading"><FileText size={21} strokeWidth={1.5} aria-hidden="true"/>
      <span id="reference-source-heading" tabIndex={-1}>参考卷</span>
      <div className="wb-material-actions" role="group" aria-label="参考卷操作">
        {name && <button type="button" className="wb-icon-button" aria-label="预览参考卷" title="预览参考卷" onClick={onPreview}><Eye size={17}/></button>}
        {pending && <button type="button" className="wb-icon-button" aria-label="移除待发送参考卷" title="移除待发送参考卷" disabled={!canUpload} onClick={onRemove}><Trash2 size={16}/></button>}
        <button type="button" className="wb-icon-button wb-source-swap" aria-label="切换参考卷来源"
          title={`切换到${source === 'library' ? '本地上传' : '参考库'}`} onClick={swap}><ArrowLeftRight size={17}/></button>
      </div>
    </div>
    <div className="wb-reference-deck" role="group" aria-label="参考卷来源牌堆">
      <div className="wb-source-deck-stage">
        {sources.map(kind => {
          const active = kind === source;
          return <div key={kind} className="wb-source-playing-card" data-source-card={kind} data-active={active}
            inert={!active} aria-hidden={!active}
            style={{ '--source-depth': active ? 0 : 1, zIndex: active ? 2 : 1 } as CSSProperties}>
            {kind === 'library' ? <button type="button" className="wb-source-card-action" aria-label="从参考库挑选"
              disabled={!canUpload} tabIndex={active ? 0 : -1} onClick={onLibrary}>
              <Library size={32} strokeWidth={1.4} aria-hidden="true"/><strong>参考库</strong><small>挑选试卷</small>
            </button> : <label className="wb-source-card-action wb-source-upload" title="选择本地参考卷">
              <UploadCloud size={32} strokeWidth={1.4} aria-hidden="true"/><strong>本地上传</strong><small>PDF / Word / 图片</small>
              <input type="file" aria-label="上传本地参考卷" accept=".pdf,.doc,.docx,.png,.jpg,.jpeg"
                disabled={!canUpload || !active} tabIndex={active ? 0 : -1} onChange={onFileChange}/>
            </label>}
          </div>;
        })}
      </div>
    </div>
    <div className="wb-material-value"><strong title={name || labels[source]}>{name || labels[source]}</strong>
      {pending ? <small>{formatFileSize(pending.size)} · 待发送</small>
        : name ? <small>已载入参考卷</small> : <small>点击牌面选择</small>}
      <span className="sr-only" role="status">当前来源：{labels[source]}</span>
    </div>
  </section>;
}
