import { Check } from 'lucide-react';
export const draftDisplayStep = (selected: number) => selected === 4 ? 2 : selected === 3 ? 3 : selected === 2 ? 1 : 0;
const steps = ['教材与要求', '初稿编辑', '分值', '定稿下载'];
export function DraftStepNavigation({ selected, actual, hasContent, onSelect }: {
  selected: number; actual: number; hasContent: boolean; onSelect: (index: number) => void;
}) {
  const current = draftDisplayStep(selected);
  return <nav className="draft-steps" aria-label="出卷进度">
    {steps.map((label, index) => <button key={label} type="button" disabled={index > 0 && !hasContent && actual !== 2}
      aria-current={index === current ? 'step' : undefined}
      title={index > 0 && !hasContent && actual !== 2 ? '请先完成教材与要求并生成初稿' : undefined}
      onClick={() => onSelect([actual < 2 ? actual : 1, 2, 4, 3][index])}>
      <span className="draft-step-number">{index < current ? <Check size={16} /> : index + 1}</span><span>{label}</span>
    </button>)}
  </nav>;
}
