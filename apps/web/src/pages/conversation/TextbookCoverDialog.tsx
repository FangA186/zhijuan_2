import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import type { TextbookSummary } from '../../types/spec';
import { api } from '../../lib/api';

export function TextbookCover({ material, compact = false }: { material: TextbookSummary; compact?: boolean }) {
  const [failed, setFailed] = useState(false);
  return <div className={`flex ${compact ? 'h-28' : 'h-40'} items-center justify-center rounded-lg bg-zinc-50 p-2`}>
    {failed ? <span role="status" className="text-xs text-zinc-500">封面暂不可用，请核对教材名称</span>
      : <img src={api.resolveTemplateUrl(`/v1/curriculum/covers/${encodeURIComponent(material.id)}.jpg`)}
        alt={`${material.title}封面`} onError={() => setFailed(true)} className="h-full max-w-full object-contain" />}
  </div>;
}
export function TextbookCoverDialog({ items, onChoose, onClose }: {
  items: TextbookSummary[]; onChoose: (material: TextbookSummary) => void; onClose: () => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    root.current?.querySelector<HTMLButtonElement>('button')?.focus();
    const keydown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); onClose(); }
      if (event.key !== 'Tab') return;
      const buttons = Array.from(root.current?.querySelectorAll<HTMLButtonElement>('button:not(:disabled)') || []);
      const first = buttons[0], last = buttons.at(-1);
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
    };
    document.addEventListener('keydown', keydown);
    return () => { document.removeEventListener('keydown', keydown); previous?.focus(); };
  }, []);
  return createPortal(<div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/40 p-4"
    onClick={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div ref={root} role="dialog" aria-modal="true" aria-labelledby="textbook-cover-title"
      className="max-h-[90dvh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white p-5 shadow-xl">
      <div className="flex items-center justify-between gap-3">
        <h2 id="textbook-cover-title" className="text-base font-semibold">请选择本次使用的教材</h2>
        <button type="button" aria-label="关闭教材选择" onClick={onClose} className="rounded-lg p-2"><X size={18} /></button>
      </div>
      <p className="mt-1 text-xs text-zinc-500">找到 {items.length} 本匹配教材，请核对封面和版本。选择后仍需确认命题要求。</p>
      <div className={`mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 ${items.length > 2 ? 'lg:grid-cols-3' : ''}`}>
        {items.map(material => <article key={material.id} className="flex flex-col rounded-xl border border-zinc-200 p-3">
          <TextbookCover material={material} />
          <h3 className="mt-3 text-sm font-medium">{material.title}</h3>
          <p className="mt-1 text-xs text-zinc-500">{[material.dims?.zxxbb?.name, material.dims?.zxxnj?.name, material.dims?.zxxcc?.name].filter(Boolean).join(' · ')}</p>
          <button type="button" aria-label={`选用${material.title}`} onClick={() => onChoose(material)}
            className="mt-3 rounded-lg bg-zinc-900 px-3 py-2 text-xs text-white">选用这本教材</button>
        </article>)}
      </div>
    </div>
  </div>, document.body);
}
