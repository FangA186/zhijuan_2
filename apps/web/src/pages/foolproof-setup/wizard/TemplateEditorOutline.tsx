import React from 'react';
import type { TemplateDocument } from '../../../types/templateDocument';

export const TemplateEditorOutline: React.FC<{ document: TemplateDocument; onNavigate: (id: string) => void }> = ({ document, onNavigate }) => <nav aria-label="试卷目录" className="space-y-1">
  <h2 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">试卷目录</h2>
  {document.sections.map((section, index) => <button key={section.id} type="button" onClick={() => onNavigate(section.id)} className="flex w-full items-start gap-2 rounded-lg px-2 py-2 text-left text-xs text-slate-700 hover:bg-indigo-50">
    <span className="font-bold text-indigo-700">{index + 1}.</span><span className="min-w-0 flex-1 break-words">{section.title || '未命名大题'}</span><span className="shrink-0 text-slate-400">{section.questions.length}题</span>
  </button>)}
</nav>;
