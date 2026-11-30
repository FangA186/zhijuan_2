import { useState } from 'react';
import { examStages, examTextbookPresets, type ExamPreset, type ExamStage } from './examTextbookPresets';

export function ExamPresetPicker({selected, onApply}: {
  selected?: ExamPreset; onApply: (preset: ExamPreset) => void;
}) {
  const [stage, setStage] = useState<ExamStage>(selected?.stage ?? '中考');
  return <div>
    <div className="wb-source-choice" role="group" aria-label="考试阶段">
      {examStages.map(name => <button type="button" key={name} aria-pressed={stage === name}
        onClick={() => setStage(name)}>{name}</button>)}
    </div>
    <div role="group" aria-label="考试教材模板" className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
      {examTextbookPresets.filter(preset => preset.stage === stage).map(preset =>
        <button key={preset.label} type="button" aria-label={preset.label} aria-pressed={selected === preset}
          onClick={() => onApply(preset)}
          className="rounded-lg border border-emerald-200 px-3 py-2 text-left hover:bg-emerald-50">
          <strong className="block text-sm text-emerald-800">{preset.subject}{selected === preset && ' · 已选'}</strong>
          <span className="text-xs text-zinc-600">{preset.description} · {preset.books.length} 册</span>
        </button>)}
    </div>
  </div>;
}
