import React from 'react';
import { Info } from 'lucide-react';
import { EnglishSpecConfig, ExamSection } from '../types/spec';
import { ExamStructurePanel } from './ExamStructurePanel';
import { EnglishThemePanel } from './EnglishThemePanel';

interface EnglishScopeConfigProps {
  materialId?: string;
  config: EnglishSpecConfig;
  onChange: (config: EnglishSpecConfig) => void;
  sections: ExamSection[];
  totalScore: string;
  durationMinutes: number | null;
  templateApplied?: { source: 'uploaded' | 'searched' | 'preset'; name: string } | null;
  onOpenTemplateModal: () => void;
  onUseDefaultPreset?: () => void;
  allowTemplateSelection?: boolean;
}

export const EnglishScopeConfig: React.FC<EnglishScopeConfigProps> = ({
  config,
  onChange,
  sections,
  totalScore,
  durationMinutes,
  templateApplied,
  onOpenTemplateModal,
  onUseDefaultPreset,
  allowTemplateSelection,
}) => {
  const selectedThemes = config.passage_themes || [];
  const themePrompt = config.theme_prompt || '';
  const toggleTheme = (theme: string) =>
    onChange({
      ...config,
      passage_themes: selectedThemes.includes(theme)
        ? selectedThemes.filter((item) => item !== theme)
        : [...selectedThemes, theme],
    });
  return (
    <div className="space-y-6">
      <div className="p-4 bg-sky-50/80 border border-sky-200/80 rounded-2xl flex items-start gap-3 text-xs text-sky-900">
        <Info className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
        <div className="leading-relaxed">
          <span className="font-bold">英语学科专属命题模式：</span>英语试卷按
          <span className="font-semibold underline decoration-sky-400">试卷模板题型大纲</span>
          （完型/阅读/语法填空/书面表达等）命题。词表页上传/选择功能已关闭，
          词汇难度按年级控制并在生成结果中标记人工复核；不声称已匹配教材词表。
        </div>
      </div>
      <ExamStructurePanel
        title="英语试卷大题结构"
        sections={sections}
        totalScore={totalScore}
        durationMinutes={durationMinutes}
        templateApplied={templateApplied}
        onOpenTemplateModal={onOpenTemplateModal}
        onUseDefaultPreset={onUseDefaultPreset}
        allowTemplateSelection={allowTemplateSelection}
      />
      <EnglishThemePanel
        selectedThemes={selectedThemes}
        themePrompt={themePrompt}
        onToggleTheme={toggleTheme}
        onChangePrompt={(value) => onChange({ ...config, theme_prompt: value })}
      />
    </div>
  );
};
