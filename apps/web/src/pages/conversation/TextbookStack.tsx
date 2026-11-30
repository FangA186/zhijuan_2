import { useRef, useState, type CSSProperties } from 'react';
import { BookOpen, ChevronLeft, ChevronRight } from 'lucide-react';
import { gsap } from 'gsap';
import { Flip } from 'gsap/Flip';
import { useGSAP } from '@gsap/react';
import { api } from '../../lib/api';
import type { SelectedTextbook } from '../../types/curriculumSelection';
import './textbookStack.css';

gsap.registerPlugin(Flip, useGSAP);

/** Cycling is a local preview only: the selected books, scope and order are never saved here. */
export function TextbookStack({ books, onChoose }: { books: SelectedTextbook[]; onChoose: () => void }) {
  const root = useRef<HTMLDivElement>(null);
  const capture = useRef<ReturnType<typeof Flip.getState> | null>(null);
  const animation = useRef<gsap.core.Timeline | null>(null);
  const [front, setFront] = useState(0);
  const [failed, setFailed] = useState<Set<string>>(() => new Set());
  const current = books[front];
  const multiple = books.length > 1;
  const cycle = (direction: number) => {
    if (!multiple || !root.current) return;
    animation.current?.progress(1);
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
      capture.current = Flip.getState(root.current.querySelectorAll('[data-cover-id]'), { props: 'opacity' });
    }
    setFront(index => (index + direction + books.length) % books.length);
  };
  useGSAP(() => {
    if (!capture.current) return;
    const state = capture.current;
    capture.current = null;
    const element = root.current!;
    const media = gsap.matchMedia();
    media.add('(prefers-reduced-motion: no-preference)', () => {
      element.dataset.stackMotion = 'playing';
      animation.current = Flip.from(state, {
        targets: element.querySelectorAll('[data-cover-id]'), props: 'opacity', scale: true,
        duration: 0.45, ease: 'power2.inOut',
        onComplete: () => { element.dataset.stackMotion = 'idle'; },
      });
      return () => { element.dataset.stackMotion = 'idle'; animation.current = null; };
    });
    return () => media.revert();
  }, { scope: root, dependencies: [front], revertOnUpdate: true });
  if (!current) return null;
  return <div ref={root} className="wb-textbook-stack" data-stack-motion="idle" data-current-book={current.material_id}>
    <button type="button" className="wb-stack-control" aria-label={multiple ? `切换教材封面，当前${current.title}` : `查看${current.title}范围`}
      title={multiple ? '点击查看下一本；方向键切换' : '查看教材与范围'} onClick={() => multiple ? cycle(1) : onChoose()}
      onKeyDown={event => {
        if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') { event.preventDefault(); cycle(event.key === 'ArrowLeft' ? -1 : 1); }
      }}>
      <span className="wb-cover-stage">
        {books.map((book, index) => {
          const depth = (index - front + books.length) % books.length;
          return <span key={book.material_id} data-cover-id={book.material_id} data-depth={depth}
            aria-hidden={depth !== 0} className="wb-stacked-cover"
            style={{ '--cover-depth': Math.min(depth, 4), zIndex: books.length - depth, opacity: depth < 4 ? 1 : 0 } as CSSProperties}>
            {failed.has(book.material_id) ? <span className="wb-cover-fallback"><BookOpen size={23}/><span>封面暂缺</span></span>
              : <img src={api.resolveTemplateUrl(`/v1/curriculum/covers/${encodeURIComponent(book.material_id)}.jpg`)}
                alt={depth === 0 ? `${book.title}封面` : ''} draggable={false} decoding="async"
                onError={() => setFailed(previous => new Set(previous).add(book.material_id))} />}
          </span>;
        })}
      </span>
    </button>
    <div className="wb-cover-caption">
      <span className="wb-cover-title" title={current.title} aria-live="polite">{current.title}</span>
      {multiple && <div className="wb-cover-pager">
        <button type="button" aria-label="上一本教材封面" title="上一本" onClick={() => cycle(-1)}><ChevronLeft size={14}/></button>
        <span aria-label={`第${front + 1}本，共${books.length}本`}>{front + 1} / {books.length}</span>
        <button type="button" aria-label="下一本教材封面" title="下一本" onClick={() => cycle(1)}><ChevronRight size={14}/></button>
      </div>}
    </div>
  </div>;
}
