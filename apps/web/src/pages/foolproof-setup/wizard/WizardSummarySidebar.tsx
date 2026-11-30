import React from 'react';
import {
  BookOpen, Target, FileSpreadsheet, Award,
  ChevronRight, CheckCircle2, ChevronDown, ChevronUp,
} from 'lucide-react';
import { formatScoreX100, calculateSectionsTotalX100 } from '../../../lib/scoring';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';
import { hasConfirmedTemplateContext } from './regionalTemplateHelpers';

interface WizardSummarySidebarProps {
  model: FoolproofSetupModel;
  currentStep: number;
  onJumpToStep: (step: number) => void;
  isMobileOpen: boolean;
  onToggleMobile: () => void;
}

export const WizardSummarySidebar: React.FC<WizardSummarySidebarProps> = ({
  model,
  onJumpToStep,
  isMobileOpen,
  onToggleMobile,
}) => {
  const { spec, totalQuestions, totalScore, isChinese, isEnglish } = model;
  const topicsCount = spec.taught_scope?.topics?.length || 0;
  const isScopeConfirmed = spec.taught_scope?.scope_confirmed ?? false;
  const currentTotalX100 = calculateSectionsTotalX100(spec.sections);
  const isBalanced = currentTotalX100 === spec.total_score_x100;

  // 待完成项清单
  const pendingItems: { label: string; step: number; hint: string }[] = [];
  if (!spec.material_id) pendingItems.push({ label: '未绑定课本教材', step: 1, hint: '点击前往选择教材' });
  if (!hasConfirmedTemplateContext(spec)) pendingItems.push({ label: '上传参考卷尚未确认', step: 2, hint: '选择省市、上传完整参考卷并确认' });
  if (!isChinese && !isEnglish) {
    if (topicsCount === 0) pendingItems.push({ label: '尚未添加考查章节', step: 2, hint: '点击前往选择章节' });
  } else if (!('english_constraints' in spec && spec.english_constraints)) {
    pendingItems.push({ label: '词表范围尚待核对', step: 2, hint: '保存配置时将核对所选图片并固定本次词表' });
  }
  if (!isScopeConfirmed) pendingItems.push({ label: '未核对考查范围', step: 2, hint: '需在第2步勾选已确认' });
  if (!isBalanced) pendingItems.push({ label: '分值尚未平衡', step: 3, hint: `相差 ${formatScoreX100(Math.abs(spec.total_score_x100 - currentTotalX100))} 分` });

  const summaryCard = (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-2xs p-4 space-y-4 text-xs">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <span className="font-bold text-slate-800 text-sm">试卷实时摘要</span>
        <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-50 text-indigo-700">
          阶段设定
        </span>
      </div>

      <div className="space-y-2.5">
        <div
          onClick={() => onJumpToStep(1)}
          className="flex items-center justify-between p-2 rounded-xl hover:bg-slate-50 cursor-pointer transition"
        >
          <div className="flex items-center gap-2">
            <BookOpen className="w-3.5 h-3.5 text-indigo-500" />
            <span className="text-slate-500">教材版本</span>
          </div>
          <div className="font-bold text-slate-800 truncate max-w-[9rem]">
            {spec.material_id ? spec.textbook || '已选教材' : '未选择'}
          </div>
        </div>

        <div
          onClick={() => onJumpToStep(2)}
          className="flex items-center justify-between p-2 rounded-xl hover:bg-slate-50 cursor-pointer transition"
        >
          <div className="flex items-center gap-2">
            <Target className="w-3.5 h-3.5 text-indigo-500" />
            <span className="text-slate-500">考查范围</span>
          </div>
          <div className="flex items-center gap-1 font-bold text-slate-800">
            <span>{isChinese ? '按参考卷结构' : isEnglish ? '按词表与语篇设置' : `${topicsCount} 个知识项`}</span>
            {(isChinese || isEnglish ? !pendingItems.some(item => item.step === 2) : isScopeConfirmed) ? (
              <span className="text-emerald-600 text-[10px]">(已确认)</span>
            ) : (
              <span className="text-amber-600 text-[10px]">(待确认)</span>
            )}
          </div>
        </div>

        <div
          onClick={() => onJumpToStep(3)}
          className="flex items-center justify-between p-2 rounded-xl hover:bg-slate-50 cursor-pointer transition"
        >
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="w-3.5 h-3.5 text-indigo-500" />
            <span className="text-slate-500">题目总量</span>
          </div>
          <div className="font-bold text-slate-800">
            {totalQuestions} 道题 ({spec.sections.length} 个题组)
          </div>
        </div>

        <div
          onClick={() => onJumpToStep(3)}
          className="flex items-center justify-between p-2 rounded-xl hover:bg-slate-50 cursor-pointer transition"
        >
          <div className="flex items-center gap-2">
            <Award className="w-3.5 h-3.5 text-indigo-500" />
            <span className="text-slate-500">满分 / 时长</span>
          </div>
          <div className="font-bold text-slate-800">
            {totalScore} 分 / {spec.duration_minutes || 90} 分钟
          </div>
        </div>
      </div>

      <div className="pt-3 border-t border-slate-100 space-y-2">
        <span className="font-bold text-slate-700 text-[11px] uppercase tracking-wider">
          待完成配置项 ({pendingItems.length})
        </span>

        {pendingItems.length === 0 ? (
          <div className="flex items-center gap-1.5 p-2.5 rounded-xl bg-emerald-50 text-emerald-800 text-[11px] font-medium">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
            <span>必要配置已填写，请继续核对规划。能否启动还需以任务和服务状态为准。</span>
          </div>
        ) : (
          <div className="space-y-1.5">
            {pendingItems.map((item, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => onJumpToStep(item.step)}
                className="w-full flex items-center justify-between p-2 rounded-xl bg-amber-50/70 hover:bg-amber-100/70 text-amber-900 text-left transition cursor-pointer"
              >
                <div>
                  <div className="font-bold">{item.label}</div>
                  <div className="text-[10px] text-amber-700">{item.hint}</div>
                </div>
                <ChevronRight className="w-3.5 h-3.5 text-amber-600" />
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  return (
    <>
      <div className="hidden lg:block w-72 shrink-0 sticky top-20 self-start">
        {summaryCard}
      </div>

      <div className="lg:hidden fixed bottom-16 inset-x-0 z-20 px-4 pointer-events-none">
        <div className="pointer-events-auto">
          {isMobileOpen ? (
            <div className="mb-2 max-w-md mx-auto shadow-xl">{summaryCard}</div>
          ) : null}
          <button
            type="button"
            onClick={onToggleMobile}
            className="w-full max-w-md mx-auto py-2 px-4 rounded-xl bg-slate-900/90 backdrop-blur-md text-white font-semibold text-xs flex items-center justify-between shadow-lg"
          >
            <span>试卷摘要与待办 ({pendingItems.length})</span>
            {isMobileOpen ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
          </button>
        </div>
      </div>
    </>
  );
};
