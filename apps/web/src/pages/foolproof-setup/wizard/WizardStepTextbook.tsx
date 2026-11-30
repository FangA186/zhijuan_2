import React from 'react';
import { BookOpen, Check, Layers, AlertCircle } from 'lucide-react';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';
import { gradeLabelForStage } from '../../../lib/stageYear';
import type { Stage } from '../../../types/spec';

export const WizardStepTextbook: React.FC<{ model: FoolproofSetupModel }> = ({ model }) => {
  const { spec, setSpec, setIsTextbookModalOpen, handleStageSelect } = model;

  const stages: { id: Stage; label: string; desc: string }[] = [
    { id: 'primary', label: '小学 (1~6年级)', desc: '直观形象、基础算术与概念' },
    { id: 'junior', label: '初中 (7~9年级)', desc: '数理逻辑、代数几何与推理论证' },
    { id: 'senior', label: '高中 (高一~高三)', desc: '抽象建模、综合探究与高考考向' },
  ];

  const yearsCount = spec.stage === 'primary' ? 6 : 3;

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <div>
        <h2 className="text-lg font-bold text-slate-900 tracking-tight flex items-center gap-2">
          <span>选择教材学段与年级</span>
        </h2>
        <p className="text-xs text-slate-500 mt-1">设置本份试卷面向的学段、年级与课标教材版本。</p>
      </div>

      {/* 学段选择 */}
      <div className="space-y-2">
        <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">第一步：学段分类</label>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {stages.map((stg) => {
            const isSelected = spec.stage === stg.id;
            return (
              <button
                key={stg.id}
                type="button"
                onClick={() => handleStageSelect(stg.id)}
                className={`p-4 rounded-2xl border text-left transition-all cursor-pointer relative ${
                  isSelected
                    ? 'border-indigo-600 bg-indigo-50/60 ring-2 ring-indigo-500/20 shadow-xs'
                    : 'border-slate-200 hover:border-slate-300 bg-white hover:bg-slate-50/50'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className={`font-bold text-sm ${isSelected ? 'text-indigo-950' : 'text-slate-800'}`}>
                    {stg.label}
                  </span>
                  {isSelected && <Check className="w-4 h-4 text-indigo-600" />}
                </div>
                <div className="text-xs text-slate-500 mt-1 leading-relaxed">{stg.desc}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* 年级选择 */}
      <div className="space-y-2">
        <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">第二步：具体年级</label>
        <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
          {Array.from({ length: yearsCount }, (_, index) => index + 1).map((year) => {
            const isSelected = spec.stage_year === year;
            const label = gradeLabelForStage(spec.stage, year);
            return (
              <button
                key={year}
                type="button"
                onClick={() => {
                  setSpec({
                    ...spec,
                    stage_year: year,
                    grade_label: label,
                    material_id: undefined,
                    textbook_cover: undefined,
                    textbook: null,
                    confirmed_template: null,
                    taught_scope: { ...spec.taught_scope, scope_confirmed: false },
                  });
                  model.setTemplateApplied(null);
                }}
                className={`py-2.5 px-2 rounded-xl text-xs font-bold border transition text-center cursor-pointer ${
                  isSelected
                    ? 'bg-indigo-600 text-white border-indigo-600 shadow-xs'
                    : 'bg-white border-slate-200 text-slate-700 hover:border-slate-300 hover:bg-slate-50'
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>

      {/* 教材版本卡片 */}
      <div className="space-y-2 pt-2">
        <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">第三步：课标教材</label>
        <div className="p-4 rounded-2xl bg-white border border-slate-200 shadow-2xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-600 border border-indigo-100 flex items-center justify-center font-bold shrink-0">
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <div className="font-bold text-sm text-slate-900 flex items-center gap-2">
                <span>{spec.material_id ? (spec.textbook || '已选教材') : '尚未关联教材版本'}</span>
                {spec.material_id && (
                  <span className="px-2 py-0.5 text-[10px] rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold">
                    已加载
                  </span>
                )}
              </div>
              <div className="text-xs text-slate-500 mt-0.5">
                {spec.material_id
                  ? '课本章节与核心知识图谱已加载，可在下一步选择具体考查章节。'
                  : '请点击右侧按钮，从知识库中检索并关联对应的课本教材。'}
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setIsTextbookModalOpen(true)}
            className="px-4 py-2 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 font-semibold text-xs rounded-xl shadow-2xs transition flex items-center gap-1.5 shrink-0 self-start sm:self-auto cursor-pointer"
          >
            <Layers className="w-3.5 h-3.5 text-indigo-600" />
            <span>{spec.material_id ? '更改教材版本' : '选择教材'}</span>
          </button>
        </div>

        {!spec.material_id && (
          <div className="flex items-center gap-2 p-3 rounded-xl bg-amber-50/70 border border-amber-200/80 text-xs text-amber-800">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
            <span>建议选择权威课本教材，以便系统智能对齐章节知识点与考查深度。</span>
          </div>
        )}
      </div>
    </div>
  );
};
