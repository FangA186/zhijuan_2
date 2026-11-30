import React from 'react';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';
import { calculateSectionsTotalX100 } from '../../../lib/scoring';
import { hasConfirmedTemplateContext } from './regionalTemplateHelpers';

interface WizardFooterActionsProps {
  model: FoolproofSetupModel;
  currentStep: number;
  onPrev: () => void;
  onNext: () => void;
}

export const WizardFooterActions: React.FC<WizardFooterActionsProps> = ({
  model,
  currentStep,
  onPrev,
  onNext,
}) => {
  const { spec, isChinese, isEnglish } = model;

  let canProceed = true;
  let blockHint = '';

  if (currentStep === 1) {
    if (!spec.stage || !spec.stage_year) {
      canProceed = false;
      blockHint = '请先选择学段和年级';
    }
  } else if (currentStep === 2) {
    const topicsCount = spec.taught_scope?.topics?.length || 0;
    const confirmed = spec.taught_scope?.scope_confirmed ?? false;
    const hasRegionTemplate = hasConfirmedTemplateContext(spec);
    if (!hasRegionTemplate) {
      canProceed = false;
      blockHint = '参考卷尚未确认';
    } else if ((spec.additional_prompt?.length || 0) > 4000) {
      canProceed = false;
      blockHint = '附加命题提示词最多4000字，请缩短后继续';
    } else if (!isChinese && !isEnglish && topicsCount === 0) {
      canProceed = false;
      blockHint = '请至少选择一个考查章节或手动补充考点';
    } else if (!confirmed) {
      canProceed = false;
      blockHint = '请勾选“我已核对并确认本次考查范围”';
    }
  } else if (currentStep === 3) {
    const currentTotal = calculateSectionsTotalX100(spec.sections);
    if (currentTotal !== spec.total_score_x100) {
      canProceed = false;
      blockHint = '各题型合计分值需与试卷设定满分一致';
    }
  }

  return (
    <div className="sticky bottom-0 z-10 bg-white/95 backdrop-blur-md border-t border-slate-200 px-4 py-3.5 mt-8 -mx-4 sm:-mx-8 rounded-b-3xl shadow-lg flex items-center justify-between gap-3">
      <div>
        {currentStep > 1 ? (
          <button
            type="button"
            onClick={onPrev}
            className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-xs rounded-xl transition flex items-center gap-1.5 cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>上一步</span>
          </button>
        ) : (
          <div className="text-xs text-slate-400 pl-1">步骤 1 / 4</div>
        )}
      </div>

      <div className="text-xs text-rose-600 font-medium max-w-sm">
        {!canProceed && blockHint && blockHint !== '参考卷尚未确认' && blockHint}
      </div>

      <div className="flex items-center gap-2">
        {currentStep < 4 ? (
          <button
            type="button"
            onClick={onNext}
            disabled={!canProceed}
            className="px-5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-xs shadow-indigo-500/20 transition flex items-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
            title={!canProceed ? blockHint : undefined}
          >
            <span>下一步</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
        ) : (
          <span className="text-xs text-slate-500 pr-1">已到达最后一步，请在上方核验后启动命题</span>
        )}
      </div>
    </div>
  );
};
