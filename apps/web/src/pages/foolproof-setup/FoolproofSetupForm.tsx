import React, { useState } from 'react';
import { WizardNavHeader } from './wizard/WizardNavHeader';
import { WizardStepTextbook } from './wizard/WizardStepTextbook';
import { WizardStepScope } from './wizard/WizardStepScope';
import { WizardStepSections } from './wizard/WizardStepSections';
import { WizardStepBlueprint } from './wizard/WizardStepBlueprint';
import { WizardSummarySidebar } from './wizard/WizardSummarySidebar';
import { WizardFooterActions } from './wizard/WizardFooterActions';
import { FoolproofSetupModals } from './FoolproofSetupModals';
import { useFoolproofSetupScope } from './useFoolproofSetupScope';
import { useFoolproofSetupGeneration } from './useFoolproofSetupGeneration';
import type { LoadedFoolproofSetupState } from './useFoolproofSetupBase';
import type { FoolproofSetupModel } from './FoolproofSetupModel';

interface Props {
  state: LoadedFoolproofSetupState;
  generationConfigured: boolean;
  onStartGeneration: (spec: LoadedFoolproofSetupState['spec']) => void;
}

export const FoolproofSetupForm: React.FC<Props> = ({ state, onStartGeneration }) => {
  const [currentStep, setCurrentStep] = useState(1);
  const [isMobileSummaryOpen, setIsMobileSummaryOpen] = useState(false);

  const scope = useFoolproofSetupScope(state);
  const generation = useFoolproofSetupGeneration(state, scope.isChinese, onStartGeneration);
  const model: FoolproofSetupModel = { ...state, ...scope, ...generation };

  const handleNext = () => setCurrentStep((prev) => Math.min(prev + 1, 4));
  const handlePrev = () => setCurrentStep((prev) => Math.max(prev - 1, 1));
  const handleJumpToStep = (step: number) => {
    setCurrentStep(step);
    setIsMobileSummaryOpen(false);
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
      {/* 顶部标题区 */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-slate-200/80">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight flex items-center gap-2">
            <span>智能命题向导</span>
            <span className="text-xs px-2.5 py-0.5 rounded-full font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200">
              分步向导模式
            </span>
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            四步快速完成出卷参数设定，由规划 Agent 智能生成题槽蓝图，支持无损回退与实时微调。
          </p>
        </div>
      </div>

      {/* 步骤进度横条 */}
      <WizardNavHeader currentStep={currentStep} onSelectStep={handleJumpToStep} />

      {/* 主体两栏布局：左侧表单工作区 + 右侧固定试卷摘要 */}
      <div className="flex flex-col lg:flex-row gap-6 items-start">
        {/* 左侧向导卡片容器 */}
        <div className="flex-1 w-full bg-white rounded-3xl border border-slate-200 shadow-2xs p-6 sm:p-8 flex flex-col justify-between min-h-[520px]">
          <div className="flex-1">
            {currentStep === 1 && <WizardStepTextbook model={model} />}
            {currentStep === 2 && <WizardStepScope model={model} />}
            {currentStep === 3 && <WizardStepSections model={model} onEditTemplate={() => handleJumpToStep(2)} />}
            {currentStep === 4 && <WizardStepBlueprint model={model} />}
          </div>

          {/* 底部操作区 */}
          <WizardFooterActions
            model={model}
            currentStep={currentStep}
            onPrev={handlePrev}
            onNext={handleNext}
          />
        </div>

        {/* 右侧常驻摘要栏 */}
        <WizardSummarySidebar
          model={model}
          currentStep={currentStep}
          onJumpToStep={handleJumpToStep}
          isMobileOpen={isMobileSummaryOpen}
          onToggleMobile={() => setIsMobileSummaryOpen((prev) => !prev)}
        />
      </div>

      {/* 弹出对话框群（教材选择、模板选择等） */}
      <FoolproofSetupModals model={model} />
    </div>
  );
};
