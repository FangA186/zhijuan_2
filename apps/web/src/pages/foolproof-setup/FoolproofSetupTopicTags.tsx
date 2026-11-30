import React from 'react';
import { Plus, X } from 'lucide-react';
import { SCOPE_SOURCE_LABELS, type ScopeSource } from '../../lib/sectionScope';

interface FoolproofSetupTopicTagsProps {
  topics: string[];
  scopeSources: Record<string, ScopeSource>;
  handleRemoveTopic: (topic: string) => void;
  customTopicInput: string;
  setCustomTopicInput: (val: string) => void;
  handleAddTopic: () => void;
}

export const FoolproofSetupTopicTags: React.FC<FoolproofSetupTopicTagsProps> = ({
  topics,
  scopeSources,
  handleRemoveTopic,
  customTopicInput,
  setCustomTopicInput,
  handleAddTopic,
}) => {
  return (
    <>
      {topics.length > 0 && (
        <div className="space-y-1.5 pt-1">
          <div className="text-xs font-semibold text-slate-600">
            已选入本次试卷的考查范围
            {scopeSources && Object.values(scopeSources).length > 0
              ? '（教材章节 / 手动补充 / 模板建议）'
              : ''}
            ：
          </div>
          <div className="flex flex-wrap gap-2">
            {topics.map((topic) => {
              const source = scopeSources[topic] || 'manual';
              return (
                <span
                  key={topic}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-brand-50 text-brand-900 text-xs font-medium border border-brand-200 shadow-2xs group"
                >
                  <span>{topic}</span>
                  <span
                    className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                      source === 'textbook'
                        ? 'bg-brand-100 text-brand-700'
                        : source === 'template'
                        ? 'bg-indigo-100 text-indigo-700'
                        : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    {SCOPE_SOURCE_LABELS[source]}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleRemoveTopic(topic)}
                    className="text-brand-400 hover:text-rose-600 transition cursor-pointer"
                    title="移除此范围"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </span>
              );
            })}
          </div>
        </div>
      )}
      <div className="pt-2">
        <div className="text-xs text-slate-500 mb-1.5">或手动补充具体考点：</div>
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={customTopicInput}
            onChange={(e) => setCustomTopicInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                handleAddTopic();
              }
            }}
            placeholder="输入考点（如：勾股定理逆定理、一元二次方程配方法），按回车添加..."
            className="flex-1 border border-slate-300 rounded-xl px-3.5 py-2 text-xs text-slate-800 focus:ring-2 focus:ring-brand-500 focus:outline-hidden"
          />
          <button
            type="button"
            onClick={handleAddTopic}
            className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-xs rounded-xl transition flex items-center gap-1 shrink-0 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>添加</span>
          </button>
        </div>
      </div>
    </>
  );
};
