import { ArrowRight } from 'lucide-react';
import { useRef, useState } from 'react';
import { gsap } from 'gsap';
import { useGSAP } from '@gsap/react';
import type { useConversation } from './useConversation';
import { WelcomeExamBackground } from './WelcomeExamBackground';
import './workbenchEntry.css';

gsap.registerPlugin(useGSAP);
export function WorkbenchWelcome({ state, onStarting }: {
  state: ReturnType<typeof useConversation>; onStarting: (pending: boolean) => void;
}) {
  const root = useRef<HTMLElement>(null);
  const [starting, setStarting] = useState(false);
  useGSAP(() => {
    const media = gsap.matchMedia();
    media.add('(prefers-reduced-motion: no-preference)', () => {
      const lines = root.current!.querySelectorAll<SVGPathElement>('.wb-welcome-mark path');
      const timeline = gsap.timeline({ defaults: { duration: 0.5, ease: 'power2.out' } });
      lines.forEach((line, index) => {
        const length = line.getTotalLength();
        timeline.fromTo(line, { strokeDasharray: length, strokeDashoffset: length },
          { strokeDashoffset: 0, clearProps: 'strokeDasharray,strokeDashoffset' }, index * 0.09);
      });
    });
    return () => media.revert();
  }, { scope: root });
  const start = async () => {
    if (starting || state.busy || state.role !== 'teacher') return;
    setStarting(true); onStarting(true);
    const created = await state.create();
    onStarting(false);
    if (!created) setStarting(false);
  };
  return <main ref={root} className="wb-welcome">
    <WelcomeExamBackground />
    <svg className="wb-welcome-mark" width="72" height="86" viewBox="0 0 72 86" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M17 5H46L62 21V76Q62 81 57 81H17Q12 81 12 76V10Q12 5 17 5Z"/>
      <path d="M46 5V21H62"/><path d="M24 37H50"/><path d="M24 48H50"/><path d="M24 59H40"/>
    </svg>
    <h1>新建试卷</h1><p>选择材料，写下要求。</p>
    <button type="button" className="wb-start" disabled={state.role !== 'teacher' || starting || state.busy}
      onClick={() => void start()}>{starting ? '正在打开…' : '开始出卷'}<ArrowRight size={18}/></button>
    {state.role !== 'teacher' && <small>当前只读，可从历史试卷查看。</small>}
  </main>;
}
