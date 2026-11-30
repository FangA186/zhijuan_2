import React from 'react';
import { AnswerScoring } from '../../components/AnswerScoring';
import { answerForQuestion, getSafeAnswerText, validationCheckId } from '../../components/exportSupport';
import { MathRenderer } from '../../lib/math';
import { questionKindLabel } from '../job-progress/jobProgressHelpers';
import type { ExamSpec } from '../../types/spec';
import type { GeneratedCandidate, QuestionPublic } from '../../types/candidate';
import { paperSectionGroups } from './paperSections';

interface Props {
  spec: ExamSpec; candidates: GeneratedCandidate[]; viewMode: 'student' | 'teacher';
  checkLabel: (id: string) => string;
}

export const ExamPaperTemplateSections: React.FC<Props> = ({ spec, candidates, viewMode, checkLabel }) => {
  const groups = paperSectionGroups(spec.sections, candidates);
  const materials = new Map((spec.provided_materials || []).map(material => [material.id, material]));
  const shown = new Set<string>();
  const sequence = { value: 0 };

  const question = (item: QuestionPublic, candidate: GeneratedCandidate, depth = 0,
                    groupValidationId?: string): React.ReactNode => {
    if (item.kind === 'material_group') {
      const groupId = item.material_group_id || item.local_id;
      const validationId = groupValidationId || item.local_id;
      shown.add(groupId);
      return <div key={item.local_id} className="space-y-4 rounded-xl border border-sky-200 bg-sky-50/40 p-3">
        <div className="text-xs font-bold text-sky-900">共享阅读材料</div>
        <div className="whitespace-pre-wrap text-sm leading-relaxed"><MathRenderer content={item.prompt} /></div>
        {item.children.map(child => question(child, candidate, depth + 1, validationId))}
      </div>;
    }
    const number = item.order || ++sequence.value;
    sequence.value = Math.max(sequence.value, number);
    const status = checkLabel(validationCheckId(item.local_id, groupValidationId));
    const answer = answerForQuestion(candidate, item.local_id);
    const answerText = answer ? getSafeAnswerText(answer, { public: item }) : '答案缺失，需复核';
    const solution = answer?.solution || answer?.explanation;
    const relatedMaterials = item.material_ids.map(id => materials.get(id)).filter((material): material is NonNullable<typeof material> => material !== undefined && !shown.has(material.id));
    relatedMaterials.forEach(material => shown.add(material.id));
    return <div key={item.local_id} className="space-y-2 rounded-xl p-2 sm:p-3">
      {relatedMaterials.map(material => <div key={material.id} className="rounded-lg border border-sky-200 bg-sky-50 p-3">
        <div className="mb-1 text-xs font-bold text-sky-900">{material.title}</div><p className="whitespace-pre-wrap text-sm">{material.text}</p>
      </div>)}
      <div className="flex items-start gap-2 text-sm leading-relaxed">
        <span className="shrink-0 font-bold">{number}.</span>
        {status && <span className="print:hidden shrink-0 text-[11px] text-slate-600">{status}</span>}
        <div className="min-w-0 flex-1"><MathRenderer content={item.prompt} />{item.score_x100 > 0 && <span className="ml-1 text-xs text-slate-500">({item.score_x100 / 100}分)</span>}</div>
      </div>
      {item.options.length > 0 && <div className="grid grid-cols-1 gap-2 pl-6 text-sm sm:grid-cols-2">
        {item.options.map((option, index) => <div key={option.id} className="flex gap-1"><b>{String.fromCharCode(65 + index)}.</b><MathRenderer content={option.content} /></div>)}
      </div>}
      {item.kind !== 'single_choice' && item.kind !== 'multiple_choice' && item.kind !== 'true_false' && viewMode === 'student' && <div className="min-h-20 rounded-lg border border-dashed border-slate-300 p-2 text-right text-[10px] text-slate-400">作答区</div>}
      {viewMode === 'teacher' && <div className="space-y-2 border-t border-dashed border-slate-200 pt-2 text-xs text-slate-700">
        <p className={`font-bold ${answer ? 'text-brand-900' : 'text-rose-700'}`}>参考答案：{answerText}</p>
        {answer && <AnswerScoring question={item} answer={answer} />}
        {solution?.length > 0 && <div className="rounded-lg bg-brand-50 p-2"><b>解析：</b><MathRenderer content={solution} /></div>}
      </div>}
      {item.children.map(child => question(child, candidate, depth + 1))}
      <span className="print:hidden text-[10px] text-slate-400">{item.kind === 'essay' ? '作文' : questionKindLabel(item.kind)}{depth ? ' · 子题' : ''}</span>
    </div>;
  };

  return <div className="space-y-6">
    {groups.map((group, index) => <section key={group.id} className="space-y-4 pt-4">
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-2 font-sans">
        <h2 className="font-bold text-base">第 {index + 1} 大题 · {group.title}</h2>
        <span className="text-xs text-slate-500">{group.question_count} 小题 · 共 {group.score_x100 / 100} 分</span>
      </header>
      {group.candidates.map(candidate => question(candidate.public, candidate))}
    </section>)}
  </div>;
};
