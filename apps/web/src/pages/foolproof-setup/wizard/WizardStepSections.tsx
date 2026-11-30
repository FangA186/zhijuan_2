import React from 'react';
import { Clock, Award } from 'lucide-react';
import { MultipleChoiceScoringField } from '../../../components/MultipleChoiceScoringField';
import { formatScoreX100, calculateSectionsTotalX100 } from '../../../lib/scoring';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';

export const WizardStepSections: React.FC<{ model: FoolproofSetupModel; onEditTemplate: () => void }> = ({ model, onEditTemplate }) => {
  const {
    spec, setSpec, totalQuestions, issuesList,
  } = model;

  const currentTotalX100 = calculateSectionsTotalX100(spec.sections);
  const targetTotalX100 = spec.total_score_x100;
  const isBalanced = currentTotalX100 === targetTotalX100;

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <div>
        <h2 className="text-lg font-bold text-slate-900 tracking-tight">题型结构与分值配置</h2>
        <p className="text-xs text-slate-500 mt-1">大题顺序、题数和逐题分值来自已确认模板；可在这里设置试卷标题和时长。</p>
        <button type="button" onClick={onEditTemplate} className="mt-2 rounded-lg border border-indigo-300 px-3 py-2 text-xs text-indigo-700">返回第二步修改模板结构并重新确认</button>
      </div>

      {/* 基本信息：标题、时长、总分 */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 p-4 bg-slate-50 rounded-2xl border border-slate-200">
        <div className="sm:col-span-2 space-y-1">
          <label className="text-xs font-semibold text-slate-600">试卷标题</label>
          <input
            type="text"
            value={spec.title}
            onChange={(e) => setSpec({ ...spec, title: e.target.value })}
            className="w-full text-xs font-semibold border border-slate-200 bg-white rounded-xl px-3 py-2 text-slate-800 focus:ring-2 focus:ring-indigo-500 focus:outline-hidden"
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-slate-600 flex items-center gap-1">
            <Clock className="w-3.5 h-3.5 text-slate-400" />
            <span>考试时长 (分钟)</span>
          </label>
          <input
            type="number"
            min={15}
            max={300}
            step={5}
            value={spec.duration_minutes || 90}
            onChange={(e) => setSpec({ ...spec, duration_minutes: Number(e.target.value) || 90 })}
            className="w-full text-xs font-semibold border border-slate-200 bg-white rounded-xl px-3 py-2 text-slate-800 focus:ring-2 focus:ring-indigo-500 focus:outline-hidden"
          />
        </div>
      </div>

      {/* 多选题特有得分设置 */}
      <MultipleChoiceScoringField spec={spec} setSpec={setSpec} />

      {/* 分值校验状态条 */}
      <div className={`p-4 rounded-2xl border transition-all ${
        isBalanced
          ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
          : 'bg-rose-50/70 border-rose-200 text-rose-900'
      }`}>
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <Award className={`w-5 h-5 ${isBalanced ? 'text-emerald-600' : 'text-rose-600'}`} />
            <div>
              <div className="font-bold text-sm">
                {isBalanced ? '分值平衡已通过' : '试卷设定总分与各题型合计不符'}
              </div>
              <div className="text-xs mt-0.5 opacity-90">
                各题型小计: {formatScoreX100(currentTotalX100)} 分 · 试卷目标满分: {formatScoreX100(targetTotalX100)} 分 · 共 {totalQuestions} 道题
              </div>
            </div>
          </div>
          {!isBalanced && (
            <span className="text-xs font-bold px-2.5 py-1 rounded-lg bg-rose-100 text-rose-800">
              差额 {formatScoreX100(Math.abs(targetTotalX100 - currentTotalX100))} 分
            </span>
          )}
        </div>
        {issuesList && issuesList.length > 0 && (
          <ul className="mt-2.5 space-y-1 text-xs list-disc pl-5">
            {issuesList.map((issue: string, idx: number) => (
              <li key={idx}>{issue}</li>
            ))}
          </ul>
        )}
      </div>

      {/* 各大题题型与逐题分值列表 */}
      <div className="space-y-3">
        <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">各大题型明细与分值设置</label>
        <div className="space-y-3">
          {spec.sections.map((section, sIndex) => {
            const secTotalX100 = section.item_scores_x100 && section.item_scores_x100.length > 0
              ? section.item_scores_x100.reduce((a, b) => a + b, 0)
              : (section.count || 0) * (section.score_each_x100 || 0);

            return (
              <div key={section.title + sIndex} className="p-4 bg-white rounded-2xl border border-slate-200 shadow-2xs space-y-3">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded-md bg-indigo-100 text-indigo-700 flex items-center justify-center font-bold text-xs">
                      {sIndex + 1}
                    </span>
                    <span className="font-bold text-sm text-slate-900">{section.title}</span>
                    <span className="text-xs text-slate-500">
                      ({section.count} 题 · 合计 {formatScoreX100(secTotalX100)} 分)
                    </span>
                  </div>
                  <div className="flex items-center gap-2 text-xs">
                    <span className="text-slate-500">已确认逐题分值:</span>
                    <span className="font-semibold text-slate-800">{(section.item_scores_x100 || Array(section.count).fill(section.score_each_x100)).map(score => formatScoreX100(score)).join('、')}</span>
                    <span className="text-slate-500">分</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
