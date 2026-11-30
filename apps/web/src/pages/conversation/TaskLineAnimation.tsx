import { useRef } from 'react';
import { gsap } from 'gsap';
import { useGSAP } from '@gsap/react';

gsap.registerPlugin(useGSAP);
export function TaskLineAnimation({ animate }: { animate: boolean }) {
  const root = useRef<SVGSVGElement>(null);
  useGSAP(() => {
    if (!animate) return;
    const media = gsap.matchMedia();
    media.add('(prefers-reduced-motion: no-preference)', () => {
      const paths = [...root.current!.querySelectorAll<SVGPathElement>('path')];
      const timeline = gsap.timeline({ repeat: -1, repeatDelay: 0.3, defaults: { ease: 'power1.inOut' } });
      paths.forEach((path, index) => {
        const length = path.getTotalLength();
        timeline.fromTo(path, { strokeDasharray: length, strokeDashoffset: length, opacity: 1 },
          { strokeDashoffset: 0, duration: index < 2 ? 0.85 : 0.35 }, index < 2 ? index * 0.12 : 0.55 + (index - 2) * 0.16);
      });
      timeline.to(paths, { opacity: 0.15, duration: 0.25 }, 1.85);
    });
    return () => media.revert();
  }, { scope: root, dependencies: [animate], revertOnUpdate: true });
  return <svg ref={root} className="wb-task-lines" viewBox="0 0 160 160" fill="none" stroke="#111111" strokeWidth="1.7"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M48 24H96L120 48V133H48Z"/><path d="M96 24V48H120M40 34H32V142H108"/>
    <path d="M62 67H103"/><path d="M62 82H103"/><path d="M62 97H103"/><path d="M62 112H85"/>
  </svg>;
}
