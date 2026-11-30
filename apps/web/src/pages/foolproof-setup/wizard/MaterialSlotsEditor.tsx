import React from 'react';
import type { TemplateSlotKind } from '../../../types/regionalTemplate';

const kinds: { value: TemplateSlotKind; label: string }[] = [
  { value: 'single_choice', label: '单项选择' }, { value: 'multiple_choice', label: '多项选择' },
  { value: 'true_false', label: '判断' }, { value: 'fill_blank', label: '填空' },
  { value: 'solution', label: '解答' }, { value: 'short_answer', label: '简答' }, { value: 'essay', label: '作文' },
];

interface Props {
  sectionId: string; count: number; scores: number[]; values: string[]; groupNumbers: string[]; disabled: boolean;
  onTypeChange: (index: number, value: TemplateSlotKind | '') => void;
  onGroupChange: (index: number, value: string) => void;
}

export const MaterialSlotsEditor: React.FC<Props> = ({ sectionId, count, scores, values, groupNumbers, disabled, onTypeChange, onGroupChange }) => (
  <div className="space-y-2 rounded-lg border border-sky-200 bg-sky-50/60 p-2 sm:col-span-3">
    <p className="text-xs font-semibold text-sky-950">材料题组子题；同一编号表示共读一篇材料，不同材料请选择不同编号。</p>
    {Array.from({ length: count }, (_, index) => <div key={index} className="grid grid-cols-1 items-center gap-2 text-[11px] sm:grid-cols-[4rem_minmax(0,1fr)_minmax(0,1fr)]">
      <span>第 {index + 1} 小题 · {(scores[index] || 0) / 100} 分</span>
      <select aria-label={`${sectionId} 第 ${index + 1} 小题题型`} disabled={disabled} value={values[index] || ''} onChange={event => onTypeChange(index, event.target.value as TemplateSlotKind | '')} className="w-full rounded border border-slate-300 bg-white px-2 py-1.5 disabled:bg-slate-100">
        <option value="">请选择内部题型</option>{kinds.map(kind => <option key={kind.value} value={kind.value}>{kind.label}</option>)}
      </select>
      <select aria-label={`${sectionId} 第 ${index + 1} 小题材料组`} disabled={disabled} value={groupNumbers[index] || ''} onChange={event => onGroupChange(index, event.target.value)} className="w-full rounded border border-slate-300 bg-white px-2 py-1.5 disabled:bg-slate-100">
        <option value="">请选择材料组</option>{Array.from({ length: count }, (_, group) => <option key={group + 1} value={String(group + 1)}>材料组 {group + 1}</option>)}
      </select>
    </div>)}
  </div>
);
