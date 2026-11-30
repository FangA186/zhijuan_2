import { useId } from 'react';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import {
  difficultyBands, difficultyDistribution, difficultyLevels, difficultySummary,
  validDifficultyPercent, validateDifficultyFields,
} from './difficultyLevels';
import type { GuidanceFields } from './guidanceFacts';

type Props = {
  values: GuidanceFields;
  update: (key: keyof GuidanceFields, value: string) => void;
  disabled?: boolean;
};

const inputClass = 'w-full min-w-0 rounded-lg border bg-white p-2';

export function DifficultyField({ values, update, disabled }: Props) {
  const statusId = useId();
  const custom = values.difficulty_level === 'custom';
  const { inputsValid, total, valid } = validateDifficultyFields(values);
  const select = (level: string) => {
    if (level === 'custom') {
      const current = difficultyDistribution(values);
      for (const { key, field } of difficultyBands) update(field, String(current[key]));
    }
    update('difficulty_level', level);
  };
  return <div className="sm:col-span-2">
    <label className="block">
      <span className="mb-1 block font-medium text-zinc-700">试卷难度</span>
      <WorkbenchSelect ariaLabel="试卷难度" value={values.difficulty_level} disabled={disabled}
        options={[{ value: '', label: '请选择', disabled: true }, ...difficultyLevels.map(level => ({ value: level.value, label: level.label }))]}
        onChange={select} />
    </label>
    {custom ? <div className="mt-2">
      <div className="grid grid-cols-3 gap-2">
        {difficultyBands.map(({ key, field, label }) => <label key={key} className="block min-w-0">
          <span className="mb-1 block text-zinc-700">{label}（%）</span>
          <input className={inputClass} type="number" min={0} max={100} step={1} inputMode="numeric"
            value={values[field]} disabled={disabled} required aria-describedby={statusId}
            aria-invalid={!validDifficultyPercent(values[field])}
            onChange={event => update(field, event.target.value)}/>
        </label>)}
      </div>
      <p id={statusId} role="status" className={`mt-2 ${valid ? 'text-zinc-600' : 'text-red-700'}`}>
        {!inputsValid ? '每项须为 0–100 的整数' : valid ? '按题数 · 合计 100%' :
          `按题数 · 合计 ${total}% · ${total < 100 ? '还差' : '超出'} ${Math.abs(100 - total)}%`}
      </p>
    </div> : values.difficulty_level && <p className="mt-2 text-zinc-600">
      按题数 · {difficultySummary(difficultyDistribution(values))}
    </p>}
  </div>;
}
