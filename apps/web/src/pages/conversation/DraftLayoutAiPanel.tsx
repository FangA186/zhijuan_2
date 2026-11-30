import { useState } from 'react';
import { RotateCcw, SlidersHorizontal, Sparkles } from 'lucide-react';
import type { DraftPaper } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';

export function DraftLayoutAiPanel({ paper, draft }: {
  paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>;
}) {
  const [open, setOpen] = useState(false);
  const [instruction, setInstruction] = useState('');
  const [running, setRunning] = useState<'teacher_edit' | 'auto_review' | 'reset' | null>(null);
  const [feedback, setFeedback] = useState('');
  const [localError, setLocalError] = useState('');

  if (!paper.content || draft.readOnly) return null;
  const override = paper.layout_override || null;
  const busy = !!running || draft.busy;

  const runEdit = async (mode: 'teacher_edit' | 'auto_review') => {
    if (busy) return;
    if (mode === 'teacher_edit' && !instruction.trim()) {
      setLocalError('请填写版式调整要求。');
      return;
    }
    setRunning(mode);
    setLocalError('');
    setFeedback('');
    try {
      const ok = await draft.editWordLayout(mode, mode === 'teacher_edit' ? instruction : '');
      if (ok) {
        if (mode === 'teacher_edit') setInstruction('');
        setFeedback(mode === 'auto_review' ? '已完成 AI 版式巡检，可重新下载 Word 预览查看。' : '版式已更新，可重新下载 Word 预览查看。');
      }
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : '版式调整失败，请重试。');
    } finally {
      setRunning(null);
    }
  };

  const runReset = async () => {
    if (busy || !override) return;
    setRunning('reset');
    setLocalError('');
    setFeedback('');
    try {
      const ok = await draft.resetWordLayout();
      if (ok) setFeedback('已恢复默认版式。');
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : '恢复失败，请重试。');
    } finally {
      setRunning(null);
    }
  };

  return <div className="rounded-xl border border-zinc-200 p-3.5 space-y-3">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex items-center gap-2 text-sm">
        <SlidersHorizontal size={16} aria-hidden="true" />
        <strong>AI 调版式</strong>
        {override && <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-xs text-zinc-700">
          版式 v{override.layout_revision}
        </span>}
      </div>
      <div className="flex items-center gap-2">
        {override && <button type="button" disabled={busy} onClick={() => void runReset()}
          className="inline-flex items-center gap-1 rounded-lg border border-zinc-300 px-2.5 py-1 text-xs hover:bg-zinc-50 disabled:opacity-50">
          <RotateCcw size={13} aria-hidden="true" />恢复默认
        </button>}
        <button type="button" aria-expanded={open} onClick={() => setOpen(v => !v)}
          className="rounded-lg border border-zinc-300 px-3 py-1 text-xs font-medium hover:bg-zinc-50">
          {open ? '收起' : '调整版式'}
        </button>
      </div>
    </div>
    {override?.summary && <p className="text-xs text-zinc-600">{override.summary}</p>}
    {open && <div className="space-y-2.5 pt-1">
      <textarea rows={2} value={instruction} disabled={busy}
        onChange={e => setInstruction(e.target.value)}
        placeholder="输入版式调整要求，例如：缩小第一与第二大题之间的留白、统一小题缩进、加宽填空括号"
        aria-label="版式调整要求"
        className="w-full rounded-lg border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-500 focus:outline-none disabled:bg-zinc-50" />
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" disabled={busy || !instruction.trim()} onClick={() => void runEdit('teacher_edit')}
          className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-50">
          <Sparkles size={14} aria-hidden="true" />
          {running === 'teacher_edit' ? '正在调整版式…' : '执行调整'}
        </button>
        <button type="button" disabled={busy} onClick={() => void runEdit('auto_review')}
          className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 px-3 py-1.5 text-xs font-medium hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-50">
          {running === 'auto_review' ? '正在巡检排版…' : 'AI 自动巡检'}
        </button>
      </div>
    </div>}
    {feedback && <p role="status" className="text-xs text-emerald-700">{feedback}</p>}
    {(localError || (running && draft.error)) && <p role="alert" className="text-xs text-red-700">{localError || draft.error}</p>}
  </div>;
}
