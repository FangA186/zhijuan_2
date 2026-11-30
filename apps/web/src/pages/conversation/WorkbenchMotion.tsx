import { useRef, type ReactNode } from 'react';
import { gsap } from 'gsap';
import { useGSAP } from '@gsap/react';

gsap.registerPlugin(useGSAP);

/** Animation never controls admission, focus, or whether content exists. */
export function WorkbenchMotion({ children, identity, className = '' }: {
  children: ReactNode; identity: string | number; className?: string;
}) {
  const root = useRef<HTMLDivElement>(null);
  useGSAP(() => {
    const element = root.current!;
    const media = gsap.matchMedia();
    media.add('(prefers-reduced-motion: no-preference)', () => {
      element.dataset.motion = 'playing';
      gsap.timeline({ defaults: { duration: 0.26, ease: 'power2.out' },
        onComplete: () => { element.dataset.motion = 'idle'; } })
        .fromTo(element, { y: 8, opacity: 0.75 }, { y: 0, opacity: 1, clearProps: 'transform,opacity' });
      return () => { element.dataset.motion = 'idle'; };
    });
    return () => media.revert();
  }, { scope: root, dependencies: [identity], revertOnUpdate: true });
  return <div ref={root} className={'wb-motion-stage ' + className} data-motion="idle">{children}</div>;
}
