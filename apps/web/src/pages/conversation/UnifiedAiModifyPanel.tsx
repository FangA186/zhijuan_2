import { useState } from 'react';
import { RotateCcw, Sparkles } from 'lucide-react';
import { PreviewAnnotationList } from './PreviewAnnotationList';
import { PaperOperationPanel } from './PaperOperationPanel';
import { isPureVisualLayoutRequest } from './unifiedEditRouting';
import type { DraftPaper } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';
import type { PreviewAnnotations } from './usePreviewAnnotations';

export function UnifiedAiModifyPanel({ paper, draft, annotations, instruction, onInstruction }: {
  paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>; annotations: PreviewAnnotations;
  instruction: string; onInstruction: (value: string) => void;
}) {
  const [layoutBusy, setLayoutBusy] = useState<'auto' | 'edit' | 'reset' | null>(null);
  const [layoutMsg, setLayoutMsg] = useState('');
  const [layoutErr, setLayoutErr] = useState('');
  const override = paper.layout_override || null;
  const busy = draft.readOnly || draft.busy || !!layoutBusy;

  const runAutoOptimize = async () => {
    if (busy) return;
    setLayoutBusy('auto'); setLayoutMsg(''); setLayoutErr('');
    try {
      const ok = await draft.editWordLayout('auto_review', '');
      if (ok) setLayoutMsg('已完成排版优化，左侧预览已刷新。');
    } catch (cause) {
      setLayoutErr(cause instanceof Error ? cause.message : '一键优化排版失败，请重试。');
    } finally { setLayoutBusy(null); }
  };

  const runReset = async () => {
    if (busy || !override) return;
    setLayoutBusy('reset'); setLayoutMsg(''); setLayoutErr('');
    try {
      const ok = await draft.resetWordLayout();
      if (ok) setLayoutMsg('已恢复默认版式。');
    } catch (cause) {
      setLayoutErr(cause instanceof Error ? cause.message : '恢复默认版式失败，请重试。');
    } finally { setLayoutBusy(null); }
  };

  const handleVisualLayoutIfMatched = async (): Promise<boolean> => {
    const userIntent = [...annotations.notes.map(n => n.comment.trim()), instruction.trim()].filter(Boolean).join('\n');
    if (!isPureVisualLayoutRequest(userIntent)) return false;
    const parts = annotations.notes.map((n, i) => {
      const ref = n.quote.trim().slice(0, 40);
      return `批注${i + 1}${ref ? `（定位参考：「${ref}」）` : ''}：${n.comment.trim()}`;
    });
    if (instruction.trim()) parts.push(instruction.trim());
    const layoutPrompt = parts.join('\n');
    setLayoutBusy('edit'); setLayoutMsg(''); setLayoutErr('');
    try {
      const ok = await draft.editWordLayout('teacher_edit', layoutPrompt);
      if (ok) {
        onInstruction('');
        if (annotations.notes.length) { annotations.clear(); annotations.setEnabled(false); }
        setLayoutMsg('版式已调整，左侧预览已刷新。');
      }
    } catch (cause) {
      setLayoutErr(cause instanceof Error ? cause.message : '版式调整失败，请重试。');
    } finally { setLayoutBusy(null); }
    return true;
  };

  return <aside className="final-annotation-sidebar" aria-label="AI 标注修改">
    <div className="final-annotate-head">
      <div className="final-annotate-title-wrap">
        <h3>AI 标注修改</h3>
        {override && <span className="final-layout-ver">版式 v{override.layout_revision}</span>}
      </div>
      <div className="final-annotate-btns">
        <button type="button" className="final-annotate-trigger"
          disabled={busy || !paper.content || annotations.notes.length >= 8}
          onClick={() => annotations.setEnabled(!annotations.enabled)}>
          {annotations.enabled ? '退出标注' : '在试卷上标注'}
        </button>
        <button type="button" className="final-annotate-optimize" disabled={busy || !paper.content}
          onClick={() => void runAutoOptimize()}>
          <Sparkles size={13} aria-hidden="true" />
          {layoutBusy === 'auto' ? '正在优化…' : '一键优化排版'}
        </button>
        {override && <button type="button" className="final-annotate-trigger" disabled={busy}
          onClick={() => void runReset()} title="恢复默认版式">
          <RotateCcw size={12} aria-hidden="true" />恢复默认
        </button>}
      </div>
    </div>
    {layoutMsg && <p role="status" className="final-layout-msg is-ok">{layoutMsg}</p>}
    {layoutErr && <p role="alert" className="final-layout-msg is-err">{layoutErr}</p>}
    {annotations.notes.length > 0 && <PreviewAnnotationList annotations={annotations} disabled={busy} />}
    <PaperOperationPanel paper={paper} draft={draft} mode="final" annotations={annotations.request}
      instructionValue={instruction} onInstructionChange={onInstruction}
      externalBusy={!!layoutBusy} onBeforeModify={handleVisualLayoutIfMatched} />
  </aside>;
}
