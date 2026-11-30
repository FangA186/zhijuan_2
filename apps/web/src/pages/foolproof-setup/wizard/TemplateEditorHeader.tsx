import React from 'react';
import { ArrowLeft, Check, Redo2, Save, Undo2 } from 'lucide-react';

interface Props {
  status: string; canUndo: boolean; canRedo: boolean; canConfirm: boolean; onBack: () => void; onSave: () => void;
  outlineExpanded: boolean; originalExpanded: boolean; onUndo: () => void; onRedo: () => void; onConfirm: () => void; onOutline: () => void; onOriginal: () => void;
}

export const TemplateEditorHeader: React.FC<Props> = props => <header className="z-30 flex w-full shrink-0 flex-wrap items-center gap-2 border-b border-slate-200 bg-white px-3 py-2 shadow-sm">
  <button type="button" onClick={props.onBack} aria-label="返回出卷向导" className="inline-flex items-center gap-1 rounded-lg px-2 py-2 text-xs text-slate-700 hover:bg-slate-100"><ArrowLeft className="h-4 w-4" /><span className="hidden sm:inline">返回向导</span></button>
  <strong className="min-w-0 flex-1 truncate text-sm text-slate-900">参考卷编辑</strong>
  <span role="status" aria-live="polite" className="max-w-32 truncate text-[11px] text-slate-500">{props.status}</span>
  <button type="button" aria-label="撤销" title="撤销 (Ctrl/⌘ Z)" disabled={!props.canUndo} onClick={props.onUndo} className="rounded-lg border p-2 disabled:opacity-40"><Undo2 className="h-4 w-4" /></button>
  <button type="button" aria-label="重做" title="重做 (Ctrl/⌘ Shift Z)" disabled={!props.canRedo} onClick={props.onRedo} className="rounded-lg border p-2 disabled:opacity-40"><Redo2 className="h-4 w-4" /></button>
  <button type="button" onClick={props.onOutline} aria-expanded={props.outlineExpanded} className="rounded-lg border px-2 py-2 text-xs lg:hidden">目录</button>
  <button type="button" onClick={props.onOriginal} aria-expanded={props.originalExpanded} className="rounded-lg border px-2 py-2 text-xs">原件</button>
  <button type="button" onClick={props.onSave} className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 px-2.5 py-2 text-xs font-semibold text-indigo-700"><Save className="h-3.5 w-3.5" /><span className="hidden sm:inline">保存</span></button>
  <button type="button" disabled={!props.canConfirm} onClick={props.onConfirm} className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-lg bg-indigo-700 px-3 py-2 text-xs font-bold text-white disabled:cursor-not-allowed disabled:bg-slate-300"><Check className="h-4 w-4" />确认模板</button>
</header>;
