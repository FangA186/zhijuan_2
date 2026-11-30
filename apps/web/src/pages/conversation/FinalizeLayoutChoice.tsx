import { CheckCircle2, Circle } from 'lucide-react';
import type { FinalLayoutMode } from './finalizeState';
import type { useDraftPaper } from './useDraftPaper';

export function FinalizeLayoutChoice({ mode, onMode, draft, pdfSource }: {
  mode: FinalLayoutMode; onMode: (value: FinalLayoutMode) => void;
  draft: ReturnType<typeof useDraftPaper>; sourceName?: string; pdfSource: boolean;
}) {
  const combined=draft.paper?.spec.paper_delivery?.mode==='combined';
  return <div className="final-output-layout">
    <strong>新版排版方式</strong>
    <div role="group" aria-label="选择新版排版方式">
      <button type="button" aria-pressed={mode !== 'standard'} disabled={draft.readOnly || draft.busy}
        onClick={() => onMode(pdfSource ? 'pdf' : 'reference')}>{mode !== 'standard' ? <CheckCircle2 size={16} /> : <Circle size={16} />}沿用参考卷版式</button>
      <button type="button" aria-pressed={mode === 'standard'} disabled={draft.readOnly || draft.busy || combined} title={combined ? '题卡合一需沿用参考卷版式' : undefined}
        onClick={async () => { if (mode !== 'standard' && await draft.selectStandardLayout()) onMode('standard'); }}>
        {mode === 'standard' ? <CheckCircle2 size={16} /> : <Circle size={16} />}标准排版</button>
    </div>
  </div>;
}
