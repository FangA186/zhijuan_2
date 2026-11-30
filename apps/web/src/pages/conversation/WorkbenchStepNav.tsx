import { useRef } from 'react';
import { BookOpen, SlidersHorizontal, Sparkles, FilePenLine, Download, Check } from 'lucide-react';
import { gsap } from 'gsap';
import { useGSAP } from '@gsap/react';
import { sixSteps } from './sixStepState';

gsap.registerPlugin(useGSAP);
const icons = [BookOpen, SlidersHorizontal, Sparkles, FilePenLine, Download];
const labels = ['材料', '设置', '出题', '编辑', '下载'];

export function WorkbenchStepNav({ selected, actual, available, reason, onSelect }: {
  selected: number; actual: number; available: (step: number) => boolean;
  reason: (step: number) => string | undefined; onSelect: (step: number) => void;
}) {
  const root = useRef<HTMLElement>(null), marker = useRef<HTMLSpanElement>(null);
  const initialized = useRef(false);
  const previous = useRef<{ x: number; scaleX: number } | null>(null);
  useGSAP(() => {
    const media = gsap.matchMedia();
    media.add({ motion: '(prefers-reduced-motion: no-preference)', reduced: '(prefers-reduced-motion: reduce)' }, context => {
      const position = () => {
        const target = root.current?.querySelector<HTMLButtonElement>('[aria-current="step"]');
        return target ? { x: target.offsetLeft, scaleX: target.offsetWidth, opacity: 1 } : { x: 0, scaleX: 1, opacity: 0 };
      };
      const targetPosition = position();
      gsap.set(marker.current, previous.current || targetPosition);
      previous.current = targetPosition;
      gsap.to(marker.current, { ...targetPosition,
        duration: initialized.current && context.conditions?.motion ? 0.3 : 0,
        ease: 'power3.out', overwrite: true });
      initialized.current = true;
      // Resize sets geometry only; do not re-enter the ancestor GSAP context from matchMedia.
      let width = root.current!.clientWidth;
      const observer = new ResizeObserver(() => {
        if (width === root.current!.clientWidth) return;
        width = root.current!.clientWidth;
        previous.current = position();
        gsap.set(marker.current, { ...previous.current, overwrite: true });
      });
      observer.observe(root.current!);
      return () => { observer.disconnect(); gsap.killTweensOf(marker.current); };
    });
    return () => media.revert();
  }, { scope: root, dependencies: [selected], revertOnUpdate: true });
  return <nav ref={root} className="six-step-nav" aria-label="出卷进度">
    <span ref={marker} className="wb-step-marker" aria-hidden="true" />
    {sixSteps.map((name, index) => {
      const Icon = icons[index];
      return <button key={name} type="button" disabled={!available(index)}
        aria-label={`${index + 1} ${name}`} aria-current={selected === index ? 'step' : undefined}
        title={reason(index) || name} onClick={() => onSelect(index)}>
        <span className="wb-step-icon"><Icon size={19} strokeWidth={1.6} aria-hidden="true" />
          {index < actual && <Check className="wb-step-done" size={9} aria-hidden="true" />}</span><span>{labels[index]}</span>
      </button>;
    })}
  </nav>;
}
