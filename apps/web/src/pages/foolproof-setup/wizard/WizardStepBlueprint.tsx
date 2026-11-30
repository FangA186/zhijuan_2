import React from 'react';
import { Sparkles, CheckCircle2, AlertTriangle, ArrowRight, ShieldCheck } from 'lucide-react';
import { AgentActivityConsole } from '../../job-progress/AgentActivityConsole';
import { questionKindLabel } from '../../job-progress/jobProgressHelpers';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';

export const WizardStepBlueprint: React.FC<{ model: FoolproofSetupModel }> = ({ model }) => {
  const {
    spec, isSubmitting, preview, previewSpec, startInFlight,
    handleOneClickGenerate, handleConfirmAndStart, confirmBlockers, canStart,
  } = model;

  const isBlueprintFresh = preview && JSON.stringify(spec) === previewSpec;

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <div>
        <h2 className="text-lg font-bold text-slate-900 tracking-tight">AI 蓝图规划与命题确认</h2>
        <p className="text-xs text-slate-500 mt-1">让规划 Agent 智能设计整卷题槽考点覆盖，核对无误后再启动出题。</p>
      </div>

      {/* 蓝图规划触发区 */}
      <div className="p-5 rounded-2xl bg-gradient-to-r from-indigo-50/80 via-purple-50/60 to-white border border-indigo-100 shadow-2xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="font-bold text-sm text-slate-900 flex items-center gap-1.5">
              <Sparkles className="w-4 h-4 text-indigo-600" />
              <span>智能规划 Agent (Hermes Blueprint Planner)</span>
            </div>
            <div className="text-xs text-slate-500 mt-1">
              基于已选章节范围与题型结构，合理分配考点分布与梯度难度，生成整卷题槽规划。
            </div>
          </div>

          <button
            type="button"
            onClick={handleOneClickGenerate}
            disabled={!model.canPlan}
            title={!model.canPlan ? confirmBlockers.find(item => item.label !== '题槽计划未生成或已过期')?.hint : undefined}
            className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 active:scale-95 text-white font-bold text-xs rounded-xl shadow-xs shadow-indigo-500/20 transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50 shrink-0"
          >
            <Sparkles className={`w-3.5 h-3.5 ${model.planningBusy ? 'animate-spin' : ''}`} />
            <span>{model.planningBusy ? '规划 Agent 构思中…' : isBlueprintFresh ? '重新规划蓝图' : '启动 AI 蓝图规划'}</span>
          </button>
        </div>

        <div className="text-[11px] text-slate-400 bg-white/70 p-2.5 rounded-xl border border-slate-100 flex items-center gap-1.5">
          <ShieldCheck className="w-3.5 h-3.5 text-indigo-500 shrink-0" />
          <span>点击此按钮将请求 DeepSeek 官方 API 规划整卷大纲并计入模型额度。规划完成后需您人工核对。</span>
        </div>

        {model.planningError && (
          <div role="alert" className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-800">
            规划失败：{model.planningError}
          </div>
        )}

        {model.planning && (
          <div className="space-y-2">
            <AgentActivityConsole
              logs={model.planning.activity || []}
              terminal={!['QUEUED', 'RUNNING'].includes(model.planning.status)}
              status={`规划进度：${model.planning.status}${model.planning.stale ? ' · 配置变更导致此结果失效' : ''}${model.planning.error ? ' · ' + model.planning.error : ''}`}
            />
            {['QUEUED', 'RUNNING'].includes(model.planning.status) && (
              <button
                type="button"
                onClick={model.cancelPlanning}
                className="text-xs text-rose-600 hover:text-rose-700 underline font-semibold cursor-pointer"
              >
                停止当前规划
              </button>
            )}
          </div>
        )}
      </div>

      {/* 蓝图题槽预览 */}
      {isBlueprintFresh && preview && (
        <div className="rounded-2xl border border-indigo-200 bg-white shadow-xs p-5 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-5 h-5 text-emerald-600" />
              <h3 className="font-bold text-slate-900 text-sm">题槽规划设计蓝图已就绪（共 {preview.slots.length} 个生成单元，{model.totalQuestions} 道小题）</h3>
            </div>
            <span className="text-xs text-slate-500">已自动对齐知识考查梯度</span>
          </div>

          {preview.planning_summary && (
            <p className="text-xs text-slate-700 bg-slate-50 p-3 rounded-xl border border-slate-100 leading-relaxed whitespace-pre-wrap">
              {preview.planning_summary}
            </p>
          )}

          <div className="max-h-64 overflow-y-auto space-y-2 pr-1">
            {preview.slots.map((slot) => (
              <div key={slot.slot_id} className="p-3 rounded-xl border border-slate-200 bg-slate-50/50 hover:bg-slate-50 transition text-xs space-y-1">
                <div className="flex items-center justify-between font-semibold text-slate-900">
                  <div className="flex items-center gap-2">
                    <span className="w-4 h-4 rounded bg-indigo-100 text-indigo-700 flex items-center justify-center text-[10px]">
                      {slot.order}
                    </span>
                    <span className="text-indigo-950 font-bold">{slot.target_topic}</span>
                    <span className="text-slate-500 font-normal">({slot.kind === 'essay' && (model.isChinese || model.isEnglish) ? '作文' : questionKindLabel(slot.kind)})</span>
                  </div>
                  <div className="flex items-center gap-2 text-slate-600 text-[11px]">
                    <span>{(slot.score_x100 || 0) / 100} 分</span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-200 text-slate-700 font-medium">
                      {{ basic: '基础题', medium: '中等题', advanced: '拔高题' }[slot.estimated_difficulty] || '标准'}
                    </span>
                  </div>
                </div>
                {slot.design_brief && (
                  <div className="text-slate-600 text-[11px] leading-relaxed pl-6">{slot.design_brief}</div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 正式启动命题操作门禁 */}
      <div className="p-5 rounded-2xl bg-white border border-slate-200 shadow-2xs space-y-4">
        <div className="flex items-center justify-between">
          <span className="text-xs font-bold text-slate-700 uppercase tracking-wider">命题启动前安全核验</span>
          {canStart && (
            <span className="text-xs font-bold text-emerald-700 flex items-center gap-1">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>全部门禁已通过</span>
            </span>
          )}
        </div>

        {confirmBlockers.length > 0 ? (
          <div role="status" className="rounded-xl bg-amber-50/80 border border-amber-200 p-3.5 space-y-2">
            <div className="text-xs font-bold text-amber-900 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
              <span>当前存在阻碍启动命题的事项，请先处理：</span>
            </div>
            <div className="space-y-1.5 pl-5">
              {confirmBlockers.map((b) => (
                <div key={b.label} className="text-xs text-amber-900">
                  <span className="font-semibold">· {b.label}：</span>
                  <span className="text-amber-700">{b.hint}</span>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="text-xs text-emerald-800 bg-emerald-50/70 p-3 rounded-xl border border-emerald-200">
            生成服务就绪、考查范围已确认、蓝图已对齐。点击下方按钮即可进入生成流水线。
          </div>
        )}

        <button
          type="button"
          onClick={handleConfirmAndStart}
          disabled={!canStart}
          className="w-full py-3.5 bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 active:scale-[0.99] text-white font-bold text-sm rounded-xl shadow-md shadow-indigo-500/20 transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <span>{startInFlight.current && !isSubmitting ? '启动结果未知，请刷新' : isSubmitting ? '正在提交生成作业…' : '确认蓝图规划，启动智能命题'}</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
