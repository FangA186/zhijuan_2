import React from 'react';
import { ChapterTreeScopeSelector } from '../../components/ChapterTreeScopeSelector';
import { ChineseScopeConfig } from '../../components/ChineseScopeConfig';
import { EnglishScopeConfig } from '../../components/EnglishScopeConfig';
import { FoolproofSetupTopicTags } from './FoolproofSetupTopicTags';
import { markTopicSources } from '../../lib/sectionScope';
import type { FoolproofSetupModel } from './FoolproofSetupModel';

export const FoolproofSetupScope: React.FC<{ model: FoolproofSetupModel }> = ({ model }) => {
  const {
    spec,
    setSpec,
    setIsTemplateModalOpen,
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
    setTemplateApplied,
  } = model;

  return (
    <>
      {isChinese ? (
        /* 语文学科模式：试卷模板 + 指定古诗文篇目 + 选文立意提示词 */
        <div className="space-y-4 pt-4 border-t border-slate-100">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="w-6 h-6 rounded-full bg-brand-600 text-white flex items-center justify-center font-bold text-xs">
                3
              </span>
              <h2 className="text-base font-bold text-slate-900">
                语文试卷结构、指定古诗文篇目与命题立意
              </h2>
            </div>
            <span className="text-xs text-slate-500">
              已指定 {spec.chinese_config?.poetry_list?.length || 0} 篇考查篇目
            </span>
          </div>
          <ChineseScopeConfig
            stage={spec.stage}
            config={spec.chinese_config || { poetry_list: [] }}
            onChange={(cfg) => setSpec({ ...spec, chinese_config: cfg, taught_scope: { ...spec.taught_scope, scope_confirmed: false } })}
            sections={spec.sections}
            totalScore={totalScore}
            durationMinutes={spec.duration_minutes}
            templateApplied={templateApplied}
            onOpenTemplateModal={() => setIsTemplateModalOpen(true)}
            onUseDefaultPreset={() => {
              setTemplateApplied({ source: 'preset', name: '语文学科标准结构' });
            }}
          />
        </div>
      ) : isEnglish ? (
        /* 英语学科模式：试卷模板 + 原版词表维护 + 题材偏好 */
        <div className="space-y-4 pt-4 border-t border-slate-100">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="w-6 h-6 rounded-full bg-brand-600 text-white flex items-center justify-center font-bold text-xs">
                3
              </span>
              <h2 className="text-base font-bold text-slate-900">
                英语试卷结构、词表与语篇题材
              </h2>
            </div>
          </div>
          <EnglishScopeConfig
            materialId={spec.material_id}
            config={spec.english_config || {}}
            onChange={(cfg) => setSpec({ ...spec, english_config: cfg, taught_scope: { ...spec.taught_scope, scope_confirmed: false } })}
            sections={spec.sections}
            totalScore={totalScore}
            durationMinutes={spec.duration_minutes}
            templateApplied={templateApplied}
            onOpenTemplateModal={() => setIsTemplateModalOpen(true)}
            onUseDefaultPreset={() => {
              setTemplateApplied({ source: 'preset', name: '英语学科标准结构' });
            }}
          />
        </div>
      ) : (
        /* 理科与事实学科模式：官方教材目录大纲章节勾选 */
        <div className="space-y-4 pt-4 border-t border-slate-100">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="w-6 h-6 rounded-full bg-brand-600 text-white flex items-center justify-center font-bold text-xs">
                3
              </span>
              <h2 className="text-base font-bold text-slate-900">选择考查范围与章节</h2>
            </div>
            <span className="text-xs text-slate-500">已选 {(spec.taught_scope?.topics || []).length} 项出卷范围</span>
          </div>
          <ChapterTreeScopeSelector
            materialId={spec.material_id}
            textbookTitle={spec.textbook || spec.title}
            existingTopics={spec.taught_scope?.topics || []}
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
            topics={spec.taught_scope?.topics || []}
            scopeSources={scopeSources}
            handleRemoveTopic={handleRemoveTopic}
            customTopicInput={customTopicInput}
            setCustomTopicInput={setCustomTopicInput}
            handleAddTopic={handleAddTopic}
          />
        </div>
      )}
          <label className="flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={spec.taught_scope.scope_confirmed}
              onChange={(event) =>
                setSpec({
                  ...spec,
                  taught_scope: { ...spec.taught_scope, scope_confirmed: event.target.checked },
                })
              }
            />
            我已确认本次考查范围
          </label>

    </>
  );
};
