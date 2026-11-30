import React from 'react';
import { selectionLabels } from '../../lib/answerScoring';
import { AnswerScoring } from '../../components/AnswerScoring';
import { ShieldCheck } from 'lucide-react';
import { GeneratedCandidate } from '../../types/candidate';
import { ValidationRecord } from '../../types/validation';
import { MathRenderer } from '../../lib/math';
import { StatusBadge } from '../../components/StatusBadge';
import { ruleEvidenceSummary, ruleCheckStatus } from '../../lib/validationPresentation';
import { ExamEditorBlindEvidence } from './ExamEditorBlindEvidence';

type Tab = 'answer' | 'blind_solve' | 'evidence';
interface Props {
  candidate: GeneratedCandidate;
  validation: ValidationRecord | null;
  activeTab: Tab;
  onTabChange: (tab: Tab) => void;
}

export const ExamEditorEvidence: React.FC<Props> = ({ candidate, validation, activeTab, onTabChange }) => (
  <div className="lg:col-span-4 bg-white p-5 rounded-2xl border border-slate-200 shadow-xs space-y-4">
    <div className="flex rounded-xl bg-slate-100 p-1 text-xs font-medium text-slate-600">
      {(['answer', 'blind_solve', 'evidence'] as const).map(tab => (
        <button key={tab} onClick={() => onTabChange(tab)} className={`flex-1 py-1.5 rounded-lg transition ${activeTab === tab ? 'bg-white text-slate-900 font-bold shadow-xs' : 'hover:text-slate-900'}`}>
          {tab === 'answer' ? '参考答案与细则' : tab === 'blind_solve' ? '盲解比对记录' : '智能质检与规范核验'}
        </button>
      ))}
    </div>
    {activeTab === 'answer' && (
      <div className="space-y-4 text-xs">
        {!candidate.private?.answers?.length && <p>答案未生成；当前仅有学生题面草稿。</p>}
        {(candidate.private?.answers || []).map((ans: any, idx: number) => {
          const answerText = selectionLabels(candidate.public, ans).join('、') || ans.answer_text || ans.accepted_answers?.[0]?.value || '见详细解析过程';
          const explanation = ans.explanation || ans.solution || [];
          return (
            <div key={idx} className="space-y-3">
              <div className="p-3 bg-brand-50/70 border border-brand-200 rounded-xl space-y-1.5">
                <span className="text-[11px] font-bold text-brand-800 block">标准参考答案:</span>
                <span className="font-mono text-sm font-bold text-brand-900 bg-white px-2 py-0.5 rounded border border-brand-200 inline-block">{answerText}</span>
              </div>
              <div className="space-y-1">
                <span className="text-[11px] font-bold text-slate-700 block">详细解析过程:</span>
                <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl leading-relaxed"><MathRenderer content={explanation} /></div>
              </div>
              <AnswerScoring question={candidate.public} answer={ans} />
            </div>
          );
        })}
      </div>
    )}
    {activeTab === 'blind_solve' && <ExamEditorBlindEvidence validation={validation} />}
    {activeTab === 'evidence' && validation && (
      <div className="space-y-3 text-xs">
        <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl space-y-1 text-emerald-900">
          <div className="font-bold flex items-center gap-1"><ShieldCheck className="w-4 h-4 text-emerald-600" />智能质检与考点规范依据</div>
          <div className="text-[11px] text-emerald-700">以下为受信服务报告的检查与证据摘要；PASS不代替教师复核，失效证据不能沿用。</div>
        </div>
        <div className="space-y-2">{(validation.rule_checks || []).map(rule => (
          <div key={rule.rule_id} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
            <div className="flex items-center justify-between"><span className="font-bold text-slate-900">{rule.name}</span><StatusBadge status={ruleCheckStatus(rule)} />{rule.execution_status === 'NOT_RUN' && <span>未执行</span>}</div>
            <p className="text-[11px] text-slate-600">{ruleEvidenceSummary(rule)}</p>
          </div>
        ))}</div>
        <div className="text-[10px] text-slate-400 font-mono pt-2 border-t border-slate-100 break-all">题目版本内容指纹: {validation.content_hash || '未报告'}</div>
      </div>
    )}
  </div>
);
