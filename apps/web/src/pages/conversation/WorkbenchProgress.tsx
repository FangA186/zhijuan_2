import { useEffect, useRef, useState } from 'react';
import { Loader2, Check, ChevronDown, ChevronLeft, ChevronRight, ChevronUp, X } from 'lucide-react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { WorkbenchStatusCard } from './WorkbenchStatusCard';
import { workbenchStatus } from './workbenchStatus';
import type { RailPanel } from './WorkbenchRail';

const LEGACY_LABELS = ['教材与材料', '确认要求', '生成试卷', '检查与导出'];
const DRAFT_LABELS = ['教材与材料', '确认基本信息', '初稿与修改', '客户定稿与文件'];
export function WorkbenchProgress({ snapshot, busy, state, actual, selected, onSelect, onOpenPanel }: {
  snapshot: WorkbenchSnapshot | null; busy: boolean; state: any; actual: number; selected: number;
  onSelect: (value: number) => void; onOpenPanel: (panel: RailPanel | null) => void;
}) {
  const [navOpen, setNavOpen] = useState(true);
  const [statusOpen, setStatusOpen] = useState(false);
  const strip = useRef<HTMLElement>(null);
  const popup = useRef<HTMLDivElement>(null);
  const labels = snapshot?.workflow_mode === 'draft_first_v1' ? DRAFT_LABELS : LEGACY_LABELS;
  const status = workbenchStatus(snapshot);
  const interrupted = Boolean(state.error) || snapshot?.execution_runtime?.ready === false;
  useEffect(() => { strip.current?.children[actual]?.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }, [actual, snapshot?.session_id]);
  useEffect(() => {
    if (!statusOpen) return;
    const handle = (event: KeyboardEvent) => { if (event.key === 'Escape') setStatusOpen(false); };
    window.addEventListener('keydown', handle);
    return () => window.removeEventListener('keydown', handle);
  }, [statusOpen]);
  const scroll = (direction: number) => strip.current?.scrollBy({ left: direction * 240,
    behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' });
  return <div className="relative z-20 shrink-0 border-b border-emerald-950/10 bg-white px-3 sm:px-6">
    <div className="flex items-center justify-between gap-3 py-2">
      <span className="text-xs font-medium text-zinc-600">出卷进度</span>
      <div className="flex items-center gap-2">
        <button type="button" aria-expanded={navOpen} aria-controls="workbench-progress-list" onClick={() => setNavOpen(value => !value)}
          className="flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs text-zinc-700 hover:bg-zinc-100">{navOpen ? '收起进度' : '展开进度'}{navOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}</button>
      </div>
    </div>
    <div id="workbench-progress-list" aria-hidden={!navOpen} inert={!navOpen} className={`grid transition-[grid-template-rows,opacity] duration-300 ease-out motion-reduce:transition-none ${navOpen ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'}`}>
      <div className="min-h-0 overflow-hidden"><div className="flex items-center gap-2 pb-3">
        <button type="button" aria-label="向左滑动进度" onClick={() => scroll(-1)} className="rounded-full border border-zinc-200 p-2 hover:bg-zinc-50"><ChevronLeft size={18} /></button>
        <nav ref={strip} aria-label="出卷进度" className="flex min-w-0 flex-1 gap-3 overflow-x-auto py-1">
          {labels.map((label, index) => <button key={label} type="button" onClick={() => onSelect(index)} aria-current={actual === index ? 'step' : undefined}
            className={`flex min-w-[175px] flex-1 items-center gap-3 rounded-xl px-3 py-2 text-left transition-colors focus-visible:outline-2 focus-visible:outline-emerald-700 ${selected === index ? 'bg-emerald-50' : 'hover:bg-zinc-50'}`}>
            <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full border text-sm font-semibold ${index < actual ? 'border-emerald-700 bg-emerald-700 text-white' : index === actual ? 'border-emerald-700 text-emerald-800' : 'border-zinc-200 text-zinc-500'}`}>{index < actual ? <Check size={17} /> : index + 1}</span>
            <span><span className="block text-sm font-semibold text-zinc-900">{label}</span><span className="text-xs text-zinc-500">{index < actual ? '已进入下一步' : index === actual ? '当前阶段' : '待进行'}</span></span>
          </button>)}
        </nav>
        <button type="button" aria-label="向右滑动进度" onClick={() => scroll(1)} className="rounded-full border border-zinc-200 p-2 hover:bg-zinc-50"><ChevronRight size={18} /></button>
      </div></div>
    </div>
    {interrupted && status.tone === 'active' && <p role="alert" className="pb-2 text-sm text-amber-900">进度读取异常，暂时无法确认任务状态；请重新读取，勿重复提交。</p>}
    <div className="flex justify-end pb-2">
        <button type="button" aria-expanded={statusOpen} aria-controls="workbench-status-popover" onClick={() => setStatusOpen(value => !value)}
          className="flex max-w-[55vw] items-center gap-2 rounded-full border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs font-medium text-zinc-800 transition-colors hover:bg-emerald-50">
          {status.tone === 'active' && !interrupted ? <Loader2 size={14} aria-hidden="true" className="shrink-0 motion-safe:animate-spin" /> : <span className={`h-2 w-2 shrink-0 rounded-full ${status.tone === 'warning' ? 'bg-amber-500' : status.tone === 'active' ? 'bg-sky-500 motion-safe:animate-pulse' : status.tone === 'success' ? 'bg-emerald-600' : 'bg-zinc-400'}`} />}
          <span className="truncate">{interrupted && status.tone === 'active' ? '进度暂不可用' : status.title}</span><ChevronDown size={14} className={`transition-transform ${statusOpen ? 'rotate-180' : ''}`} />
        </button>
    </div>
    <div id="workbench-status-popover" ref={popup} aria-hidden={!statusOpen} inert={!statusOpen}
      className={`absolute right-3 top-full z-30 w-[min(42rem,calc(100vw-1.5rem))] origin-top-right transition-[opacity,transform] duration-200 ease-out motion-reduce:transition-none ${statusOpen ? 'translate-y-2 scale-100 opacity-100' : 'pointer-events-none -translate-y-1 scale-95 opacity-0'}`}>
      <div className="rounded-2xl bg-white p-2 shadow-xl"><div className="flex justify-end"><button type="button" aria-label="关闭状态详情" onClick={() => setStatusOpen(false)} className="rounded p-1 text-zinc-600 hover:bg-zinc-100"><X size={16} /></button></div>
        <WorkbenchStatusCard snapshot={snapshot} busy={busy} state={state} onOpenPanel={panel => { setStatusOpen(false); onOpenPanel(panel); }} />
      </div>
    </div>
  </div>;
}
