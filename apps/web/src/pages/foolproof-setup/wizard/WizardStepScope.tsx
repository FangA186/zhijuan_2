import React from 'react';
import { ChapterTreeScopeSelector } from '../../../components/ChapterTreeScopeSelector';
import { ChineseScopeConfig } from '../../../components/ChineseScopeConfig';
import { EnglishScopeConfig } from '../../../components/EnglishScopeConfig';
import { FoolproofSetupTopicTags } from '../FoolproofSetupTopicTags';
import { markTopicSources } from '../../../lib/sectionScope';
import type { FoolproofSetupModel } from '../FoolproofSetupModel';
import { RegionalTemplatePanel } from './RegionalTemplatePanel';
import { AdditionalPromptPanel } from './AdditionalPromptPanel';

export const WizardStepScope: React.FC<{ model: FoolproofSetupModel }> = ({ model }) => {
  const {
    spec,
    setSpec,
    customTopicInput,
    setCustomTopicInput,
    handleAddTopic,
    handleRemoveTopic,
    totalScore,
    scopeSources,
    scopeContext,
    isChinese,
    isEnglish,
    templateApplied,
  } = model;

  const topics = spec.taught_scope?.topics || [];
  const scopeConfirmed = spec.taught_scope?.scope_confirmed ?? false;

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      <RegionalTemplatePanel model={model} />
      <AdditionalPromptPanel model={model} />
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <h2 className="text-lg font-bold text-slate-900 tracking-tight">设置学科考查内容</h2>
          <p className="text-xs text-slate-500 mt-1">
            {isChinese
              ? '可补充古诗文篇目、阅读主题或作文要求，也可以直接使用参考卷结构'
              : isEnglish
              ? '配置考查词表范围与语篇题材'
              : '选择课本章节、考查考点及知识范围'}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs px-2.5 py-1 rounded-full font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200">
            已选 {topics.length} 个知识点 / 考查项
          </span>
        </div>
      </div>

      {isChinese ? (
        <ChineseScopeConfig
          stage={spec.stage}
          config={spec.chinese_config || { poetry_list: [] }}
          onChange={(cfg) => setSpec({ ...spec, chinese_config: cfg, taught_scope: { ...spec.taught_scope, scope_confirmed: false } })}
          sections={spec.sections}
          totalScore={totalScore}
          durationMinutes={spec.duration_minutes}
          templateApplied={templateApplied}
          allowTemplateSelection={false}
          onOpenTemplateModal={() => {}}
        />
      ) : isEnglish ? (
        <EnglishScopeConfig
          materialId={spec.material_id}
          config={spec.english_config || {}}
          onChange={(cfg) => setSpec({ ...spec, english_config: cfg, taught_scope: { ...spec.taught_scope, scope_confirmed: false } })}
          sections={spec.sections}
          totalScore={totalScore}
          durationMinutes={spec.duration_minutes}
          templateApplied={templateApplied}
          allowTemplateSelection={false}
          onOpenTemplateModal={() => {}}
        />
      ) : (
        <div className="space-y-4">
          <ChapterTreeScopeSelector
            materialId={spec.material_id}
            textbookTitle={spec.textbook || spec.title}
            existingTopics={topics}
            existingExcluded={spec.taught_scope?.excluded_topics || []}
            onAddTopics={(newTopics) => {
              setSpec((prev) => {
                if (!prev) return prev;
                const merged = Array.from(new Set([...(prev.taught_scope?.topics || []), ...newTopics]));
                markTopicSources(scopeContext, newTopics, 'textbook');
                return {
                  ...prev,
                  taught_scope: { ...prev.taught_scope, topics: merged, scope_confirmed: false },
                };
              });
            }}
            onRemoveTopic={(topicToRemove) => {
              setSpec((prev) => {
                if (!prev) return prev;
                return {
                  ...prev,
                  taught_scope: {
                    ...prev.taught_scope,
                    scope_confirmed: false,
                    topics: (prev.taught_scope?.topics || []).filter((t) => t !== topicToRemove),
                  },
                };
              });
            }}
            onRemoveTopics={(topicsToRemove) => {
              const removeSet = new Set(topicsToRemove);
              setSpec((prev) => {
                if (!prev) return prev;
                return {
                  ...prev,
                  taught_scope: {
                    ...prev.taught_scope,
                    scope_confirmed: false,
                    topics: (prev.taught_scope?.topics || []).filter((t) => !removeSet.has(t)),
                  },
                };
              });
            }}
            onClearAllTopics={() => {
              setSpec((prev) => {
                if (!prev) return prev;
                return {
                  ...prev,
                  taught_scope: {
                    ...prev.taught_scope,
                    scope_confirmed: false,
                    topics: [],
                  },
                };
              });
            }}
          />

          <FoolproofSetupTopicTags
            topics={topics}
            scopeSources={scopeSources}
            handleRemoveTopic={handleRemoveTopic}
            customTopicInput={customTopicInput}
            setCustomTopicInput={setCustomTopicInput}
            handleAddTopic={handleAddTopic}
          />


        </div>
      )}
          {/* 确认范围勾选 */}
          <div className="pt-2">
            <label
              className={`flex items-center gap-3 p-3.5 rounded-2xl border transition cursor-pointer ${
                scopeConfirmed
                  ? 'bg-emerald-50/70 border-emerald-300 text-emerald-900 shadow-2xs'
                  : 'bg-amber-50/60 border-amber-200 text-amber-900'
              }`}
            >
              <input
                type="checkbox"
                checked={scopeConfirmed}
                onChange={(e) =>
                  setSpec({
                    ...spec,
                    taught_scope: { ...spec.taught_scope, scope_confirmed: e.target.checked },
                  })
                }
                className="w-4 h-4 rounded text-indigo-600 focus:ring-indigo-500 cursor-pointer"
              />
              <div>
                <div className="font-semibold text-xs sm:text-sm">
                  我已核对并确认本次试卷考查范围
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  确认后，AI 规划 Agent 将基于本范围设计知识点分布，避免超纲命题。
                </div>
              </div>
            </label>
          </div>
    </div>
  );
};
