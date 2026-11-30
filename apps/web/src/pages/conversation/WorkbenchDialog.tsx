import { useRef, type ReactNode } from 'react';
import { gsap } from 'gsap';
import { useGSAP } from '@gsap/react';

gsap.registerPlugin(useGSAP);

export function WorkbenchDialog({ title, close, children, open = true, className = 'draft-tool-dialog' }: {
  open?: boolean; title: string; close: () => void; children: ReactNode; className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null), closing = useRef(false);
  const finish = useRef(close);
  finish.current = close;
  const { contextSafe } = useGSAP(() => {
    const dialog = ref.current!;
    if (!open) return;
    const trigger = document.activeElement;
    closing.current = false;
    dialog.showModal();
    const media = gsap.matchMedia();
    media.add('(prefers-reduced-motion: no-preference)', () => {
      gsap.fromTo(dialog, { y: 12, opacity: 0.6, scale: 0.99 },
        { y: 0, opacity: 1, scale: 1, duration: 0.24, ease: 'power2.out', clearProps: 'transform,opacity' });
    });
    return () => {
      media.revert();
      dialog.close();
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true });
    };
  }, { scope: ref, dependencies: [open], revertOnUpdate: true });
  const dismiss = contextSafe(() => {
    if (closing.current) return;
    closing.current = true;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { finish.current(); return; }
    gsap.to(ref.current, { y: 6, opacity: 0, duration: 0.14, ease: 'power1.in', overwrite: true,
      onComplete: () => finish.current() });
  });
  return <dialog ref={ref} className={className + ' wb-dialog'} aria-label={title}
    onCancel={event => { event.preventDefault(); dismiss(); }}
    onClick={event => {
      if (!(event.target instanceof Element) || event.target.closest('dialog') !== ref.current) return;
      if (event.target.closest('[data-dismiss]') || event.target.hasAttribute('data-dismiss-self')) dismiss();
      if (event.target !== ref.current) return;
      const box = ref.current!.getBoundingClientRect();
      if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) dismiss();
    }}>{children}</dialog>;
}
