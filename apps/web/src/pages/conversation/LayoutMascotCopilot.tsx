import { useEffect, useRef, useState } from 'react';
import { RotateCcw, Sparkles, X } from 'lucide-react';
import { LayoutMascotSvg } from './LayoutMascotSvg';
import type { DraftPaper } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';
import './layoutMascot.css';

const STORAGE_KEY = 'zhijuan.layoutMascotPos.v1';
const BTN_W = 72;
const BTN_H = 82;
const POP_W = 360;
const POP_H = 228;

function clampPos(x: number, y: number) {
  const maxX = Math.max(12, window.innerWidth - BTN_W - 12);
  const maxY = Math.max(12, window.innerHeight - BTN_H - 12);
  return { x: Math.min(Math.max(12, x), maxX), y: Math.min(Math.max(12, y), maxY) };
}

function initialPos() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as { x?: number; y?: number };
      if (typeof parsed.x === 'number' && typeof parsed.y === 'number') {
        return clampPos(parsed.x, parsed.y);
      }
    }
  } catch { /* ignore storage errors */ }
  return clampPos(window.innerWidth - BTN_W - 28, window.innerHeight - BTN_H - 96);
}

export function LayoutMascotCopilot({ paper, draft }: {
  paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>;
}) {
  const [pos, setPos] = useState(initialPos);
  const [dragging, setDragging] = useState(false);
  const [open, setOpen] = useState(false);
  const [instruction, setInstruction] = useState('');
  const [running, setRunning] = useState<'teacher_edit' | 'auto_review' | 'reset' | null>(null);
  const [feedback, setFeedback] = useState('');
  const [localError, setLocalError] = useState('');
  const dragRef = useRef<{ id: number; startX: number; startY: number; origX: number; origY: number; moved: boolean } | null>(null);
  const popRef = useRef<HTMLDivElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const onResize = () => setPos(p => clampPos(p.x, p.y));
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    const onDown = (e: PointerEvent) => {
      const target = e.target as Node | null;
      if (popRef.current?.contains(target) || btnRef.current?.contains(target)) return;
      setOpen(false);
    };
    window.addEventListener('keydown', onKey);
    window.addEventListener('pointerdown', onDown);
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('pointerdown', onDown); };
  }, [open]);

  if (!paper.content || draft.readOnly) return null;
  const override = paper.layout_override || null;
  const busy = !!running || draft.busy;

  const onPointerDown = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = { id: e.pointerId, startX: e.clientX, startY: e.clientY, origX: pos.x, origY: pos.y, moved: false };
    setDragging(true);
  };

  const onPointerMove = (e: React.PointerEvent<HTMLButtonElement>) => {
    const state = dragRef.current;
    if (!state || state.id !== e.pointerId) return;
    const dx = e.clientX - state.startX;
    const dy = e.clientY - state.startY;
    if (!state.moved && Math.hypot(dx, dy) >= 5) state.moved = true;
    if (state.moved) setPos(clampPos(state.origX + dx, state.origY + dy));
  };

  const onPointerUp = (e: React.PointerEvent<HTMLButtonElement>) => {
    const state = dragRef.current;
    if (!state || state.id !== e.pointerId) return;
    dragRef.current = null;
    setDragging(false);
    if (state.moved) {
      const next = clampPos(state.origX + (e.clientX - state.startX), state.origY + (e.clientY - state.startY));
      setPos(next);
      try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next)); } catch { /* ignore */ }
    } else {
      setOpen(v => !v);
    }
  };

  const runEdit = async (mode: 'teacher_edit' | 'auto_review') => {
    if (busy) return;
    if (mode === 'teacher_edit' && !instruction.trim()) { setLocalError('请填写版式调整要求。'); return; }
    setRunning(mode); setLocalError(''); setFeedback('');
    try {
      const ok = await draft.editWordLayout(mode, mode === 'teacher_edit' ? instruction : '');
      if (ok) {
        if (mode === 'teacher_edit') setInstruction('');
        setFeedback(mode === 'auto_review' ? '已完成排版优化，可点「Word 预览」或查看最新预览。' : '版式已更新，可点「Word 预览」或查看最新预览。');
      }
    } catch (cause) { setLocalError(cause instanceof Error ? cause.message : '版式调整失败，请重试。'); }
    finally { setRunning(null); }
  };

  const runReset = async () => {
    if (busy || !override) return;
    setRunning('reset'); setLocalError(''); setFeedback('');
    try {
      const ok = await draft.resetWordLayout();
      if (ok) setFeedback('已恢复默认版式。');
    } catch (cause) { setLocalError(cause instanceof Error ? cause.message : '恢复失败，请重试。'); }
    finally { setRunning(null); }
  };

  const vw = typeof window === 'undefined' ? 1280 : window.innerWidth;
  const vh = typeof window === 'undefined' ? 800 : window.innerHeight;
  const popLeft = Math.min(Math.max(12, pos.x > vw / 2 ? pos.x - POP_W - 12 : pos.x + BTN_W + 12), Math.max(12, vw - POP_W - 12));
  const popTop = Math.min(Math.max(12, pos.y > vh / 2 ? pos.y + BTN_H - POP_H : pos.y), Math.max(12, vh - POP_H - 12));

  return <>
    <div className="layout-mascot-anchor" style={{ left: pos.x, top: pos.y }}>
      <button ref={btnRef} type="button" aria-label="AI 调版式" aria-expanded={open}
        title="拖动可移动位置，点击打开 AI 调版式"
        className={`layout-mascot-btn${dragging ? ' is-dragging' : ''}`}
        onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp}
        onPointerCancel={() => { dragRef.current = null; setDragging(false); }}>
        <LayoutMascotSvg busy={busy} open={open} />
        <span className="layout-mascot-tag">AI 调版式</span>
        {override && <span className="layout-mascot-badge" aria-hidden="true" />}
      </button>
    </div>
    {open && <div ref={popRef} role="dialog" aria-label="AI 调版式"
      className="layout-mascot-popover" style={{ left: popLeft, top: popTop }}>
      <div className="lm-pop-head">
        <div className="lm-pop-title">
          <span className="lm-pop-icon" aria-hidden="true"><Sparkles size={13} /></span>
          <strong>AI 调版式</strong>
          {override && <span className="lm-pop-ver">v{override.layout_revision}</span>}
        </div>
        <button type="button" aria-label="关闭 AI 调版式" onClick={() => setOpen(false)} className="lm-pop-close">
          <X size={15} />
        </button>
      </div>
      <div className="lm-pop-body">
        {override?.summary && <p className="lm-pop-summary">{override.summary}</p>}
        <textarea rows={3} value={instruction} disabled={busy}
          onChange={e => setInstruction(e.target.value)}
          onKeyDown={e => { if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && instruction.trim()) void runEdit('teacher_edit'); }}
          placeholder="仅调视觉排版，如：主标题居中、缩小间距、收紧折行（改文字请用「AI 标注修改」）"
          aria-label="版式调整要求"
          className="lm-pop-input" />
      </div>
      <div className="lm-pop-actions">
        <div className="lm-pop-secondary-group">
          <button type="button" disabled={busy} onClick={() => void runEdit('auto_review')} className="lm-pop-btn-sec">
            {running === 'auto_review' ? '正在优化…' : '一键优化排版'}
          </button>
          {override && <button type="button" disabled={busy} onClick={() => void runReset()} className="lm-pop-btn-sec">
            <RotateCcw size={12} aria-hidden="true" />恢复默认
          </button>}
        </div>
        <button type="button" disabled={busy || !instruction.trim()} onClick={() => void runEdit('teacher_edit')}
          className="lm-pop-btn-pri">
          <Sparkles size={13} aria-hidden="true" />
          {running === 'teacher_edit' ? '正在调整…' : '执行调整'}
        </button>
      </div>
      {feedback && <p role="status" className="lm-pop-msg is-ok">{feedback}</p>}
      {(localError || (running && draft.error)) && <p role="alert" className="lm-pop-msg is-err">{localError || draft.error}</p>}
    </div>}
  </>;
}
