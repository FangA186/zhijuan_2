import { validationStatus } from '../../lib/validationPresentation';
import React from 'react';
import { GeneratedCandidate } from '../../types/candidate';
import { ValidationRecord } from '../../types/validation';
import { StatusBadge } from '../../components/StatusBadge';
import { formatScoreX100 } from '../../lib/scoring';
import type { ExamSpec } from '../../types/spec';
import { questionKindLabel } from '../job-progress/jobProgressHelpers';
import { paperSectionGroups, questionCount, questionScoreX100 } from '../exam-paper/paperSections';

interface Props {
  spec: ExamSpec;
  candidates: GeneratedCandidate[];
  validationRecords: Record<string, ValidationRecord>;
  currentId: string;
  onSelect: (id: string) => void;
}

export const ExamEditorQuestionList: React.FC<Props> = ({ spec, candidates, validationRecords, currentId, onSelect }) => {
  const groups = paperSectionGroups(spec.sections, candidates);
  const totalQuestions = groups.reduce((sum, group) => sum + group.question_count, 0);
  let number = 0;
  return <div className="lg:col-span-3 bg-white p-4 rounded-2xl border border-slate-200 shadow-xs space-y-3 max-h-[820px] overflow-y-auto">
    <div className="flex items-center justify-between border-b border-slate-100 pb-2">
      <span className="font-bold text-xs text-slate-700">题目目录与状态</span>
      <span className="text-[11px] text-slate-400">共 {totalQuestions} 小题 · {candidates.length} 个题组</span>
    </div>
    {groups.map((group, groupIndex) => <section key={group.id} className="space-y-1.5">
      <h3 className="sticky top-0 z-10 rounded-md bg-slate-100 px-2 py-1 text-[11px] font-bold text-slate-700">第 {groupIndex + 1} 大题 · {group.title}</h3>
      {group.candidates.map(cand => {
        number += 1;
        const val = validationRecords[cand.public.local_id];
        const isSelected = cand.public.local_id === currentId;
        const snippet = cand.public.kind === 'material_group' ? '共享材料及其子题' : cand.public.prompt[0]?.type === 'text' ? cand.public.prompt[0].text.slice(0, 24) : '试题';
        return (
          <button key={cand.public.local_id} onClick={() => onSelect(cand.public.local_id)}
            className={`w-full p-2.5 rounded-xl border text-left transition-all flex items-center justify-between gap-2 ${isSelected ? 'border-brand-500 bg-brand-50/60 ring-2 ring-brand-500/20 shadow-xs' : 'border-slate-200 hover:border-slate-300 bg-white'}`}>
            <div className="flex items-center gap-2 overflow-hidden">
              <span className={`w-6 h-6 rounded-md flex items-center justify-center font-bold text-xs shrink-0 ${isSelected ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-700'}`}>{number}</span>
              <div className="truncate">
                <div className="text-xs font-semibold text-slate-900 truncate">
                  {questionKindLabel(cand.public.kind)} · {snippet}{cand.public.children.length ? `（${questionCount(cand.public)} 小题）` : ''}
                </div>
                <div className="text-[10px] text-slate-400">{formatScoreX100(questionScoreX100(cand.public))} 分</div>
              </div>
            </div>
            {val ? <StatusBadge status={validationStatus(val)} /> : <span className="shrink-0 text-[11px] text-amber-700">检查未知或已失效</span>}
          </button>
        );
      })}
    </section>)}
  </div>;
};
