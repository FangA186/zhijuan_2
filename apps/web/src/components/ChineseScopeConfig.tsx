import React, { useState } from 'react';
import { ChineseSpecConfig, Stage, ExamSection } from '../types/spec';
import { POETRY_PRESETS_BY_STAGE } from './chinesePresets';
import { ExamStructurePanel } from './ExamStructurePanel';
import { ChinesePoetryPanel } from './ChinesePoetryPanel';
import { ChineseThemePanel } from './ChineseThemePanel';

interface ChineseScopeConfigProps {
  stage: Stage;
  config: ChineseSpecConfig;
  onChange: (config: ChineseSpecConfig) => void;
  sections: ExamSection[];
  totalScore: string;
  durationMinutes: number | null;
  templateApplied?: { source: 'uploaded' | 'searched' | 'preset'; name: string } | null;
  onOpenTemplateModal: () => void;
  onUseDefaultPreset?: () => void;
  allowTemplateSelection?: boolean;
}

export const ChineseScopeConfig: React.FC<ChineseScopeConfigProps> = ({
  stage,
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
  const [customPoetryInput, setCustomPoetryInput] = useState('');
  const poetryList = config.poetry_list || [];
  const themePrompt = config.theme_prompt || '';
  const writingPrompt = config.writing_prompt || '';
  const addPoetry = (item: string) => {
    const value = item.trim();
    if (value && !poetryList.includes(value)) onChange({ ...config, poetry_list: [...poetryList, value] });
  };
  const removePoetry = (item: string) => onChange({ ...config, poetry_list: poetryList.filter((value) => value !== item) });
  const addCustomPoetry = () => {
    if (!customPoetryInput.trim()) return;
    const next = [...poetryList];
    customPoetryInput.split(/[,，\n\s]+/).map((value) => value.trim()).filter(Boolean).forEach((value) => { if (!next.includes(value)) next.push(value); });
    onChange({ ...config, poetry_list: next });
    setCustomPoetryInput('');
  };
  const appendTheme = (tag: string) => {
    const current = themePrompt.trim();
    if (!current) onChange({ ...config, theme_prompt: tag });
    else if (!current.includes(tag)) onChange({ ...config, theme_prompt: `${current}；${tag}` });
  };

  return (
    <div className="space-y-6">
      <ExamStructurePanel
        title="试卷结构与大题题型"
        sections={sections}
        totalScore={totalScore}
        durationMinutes={durationMinutes}
        templateApplied={templateApplied}
        onOpenTemplateModal={onOpenTemplateModal}
        onUseDefaultPreset={onUseDefaultPreset}
        allowTemplateSelection={allowTemplateSelection}
      />
      <ChinesePoetryPanel poetryList={poetryList} presets={POETRY_PRESETS_BY_STAGE[stage] || POETRY_PRESETS_BY_STAGE.junior} input={customPoetryInput} setInput={setCustomPoetryInput} onAdd={addPoetry} onRemove={removePoetry} onAddCustom={addCustomPoetry} onClear={() => onChange({ ...config, poetry_list: [] })} />
      <ChineseThemePanel themePrompt={themePrompt} writingPrompt={writingPrompt} onChangeTheme={(value) => onChange({ ...config, theme_prompt: value })} onChangeWriting={(value) => onChange({ ...config, writing_prompt: value })} onAppendTheme={appendTheme} />
    </div>
  );
};
