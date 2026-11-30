import React from 'react';
import { Sparkles } from 'lucide-react';
import { THEME_TAGS } from './chinesePresets';

interface ChineseThemePanelProps {
  themePrompt: string;
  writingPrompt: string;
  onChangeTheme: (value: string) => void;
  onChangeWriting: (value: string) => void;
  onAppendTheme: (tag: string) => void;
}

export const ChineseThemePanel: React.FC<ChineseThemePanelProps> = ({ themePrompt, writingPrompt, onChangeTheme, onChangeWriting, onAppendTheme }) => (
  <details className="p-5 rounded-2xl bg-white border border-slate-200 shadow-2xs space-y-4">
    <summary className="flex cursor-pointer items-center gap-2">
      <div className="w-7 h-7 rounded-lg bg-indigo-100 text-indigo-700 flex items-center justify-center font-bold text-xs"><Sparkles className="w-4 h-4" /></div>
      <div>
        <div className="text-sm font-bold text-slate-900">阅读和作文要求（可选）</div>
        <div className="text-xs text-slate-500">想指定阅读主题或作文题目时再展开填写；留空也可以出卷。</div>
      </div>
    </summary>
    <div className="space-y-1.5">
      <div className="text-xs text-slate-500">阅读主题示例（点击填入，可不选）：</div>
      <div className="flex flex-wrap gap-1.5">
        {THEME_TAGS.map((tag) => <button key={tag} type="button" onClick={() => onAppendTheme(tag)} className="px-2.5 py-1 text-xs rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-800 border border-indigo-200 transition cursor-pointer">+ {tag}</button>)}
      </div>
    </div>
    <div className="space-y-1.5">
      <label className="block text-xs font-semibold text-slate-700">希望阅读文章围绕什么主题？（可选）</label>
      <textarea rows={2} value={themePrompt} onChange={(e) => onChangeTheme(e.target.value)} placeholder="例如：校园生活、人与自然，或希望文章语言简单易懂。留空由 AI 安排。" className="w-full border border-slate-300 rounded-xl p-3 text-xs text-slate-800 focus:ring-2 focus:ring-brand-500 focus:outline-hidden leading-relaxed" />
    </div>
    <div className="space-y-1.5">
      <label className="block text-xs font-semibold text-slate-700">作文题目或要求（可选）：</label>
      <input type="text" value={writingPrompt} onChange={(e) => onChangeWriting(e.target.value)} placeholder="例如：写一次难忘的经历，或指定作文题目。留空按年级和参考卷题型安排。" className="w-full border border-slate-300 rounded-xl px-3.5 py-2 text-xs text-slate-800 focus:ring-2 focus:ring-brand-500 focus:outline-hidden" />
    </div>
  </details>
);
