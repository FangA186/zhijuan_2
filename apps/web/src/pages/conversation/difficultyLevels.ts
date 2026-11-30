export const difficultyLevels = [
  { value: 'easy', label: '简单', distribution: { basic: 70, medium: 25, advanced: 5 } },
  { value: 'medium', label: '中等', distribution: { basic: 50, medium: 30, advanced: 20 } },
  { value: 'hard', label: '困难', distribution: { basic: 30, medium: 40, advanced: 30 } },
  { value: 'competition', label: '竞赛', distribution: { basic: 10, medium: 30, advanced: 60 } },
  { value: 'custom', label: '自定义比例' },
] as const;

export const difficultyBands = [
  { key: 'basic', field: 'difficulty_basic', label: '基础' },
  { key: 'medium', field: 'difficulty_medium', label: '中档' },
  { key: 'advanced', field: 'difficulty_advanced', label: '困难' },
] as const;

type Distribution = Record<(typeof difficultyBands)[number]['key'], number>;
type DifficultyFields = Record<(typeof difficultyBands)[number]['field'], string>;
type DifficultyForm = DifficultyFields & { difficulty_level: string };

export function difficultyLabel(value: unknown): string {
  return difficultyLevels.find(level => level.value === value)?.label ?? '中等';
}

export function presetDistribution(value: unknown): Distribution {
  const level = difficultyLevels.find(level => level.value === value);
  return level && 'distribution' in level ? level.distribution : difficultyLevels[1].distribution;
}

export function validDifficultyPercent(value: string): boolean {
  return /^\d+$/.test(value) && Number(value) <= 100;
}

export function validateDifficultyFields(values: DifficultyFields) {
  const percentages = difficultyBands.map(({ field }) => values[field]);
  const inputsValid = percentages.every(validDifficultyPercent);
  const total = percentages.reduce((sum, value) => sum + Number(value), 0);
  return { inputsValid, total, valid: inputsValid && total === 100 };
}

export function difficultyDistribution(values: DifficultyForm): Distribution {
  if (values.difficulty_level !== 'custom') return presetDistribution(values.difficulty_level);
  return {
    basic: Number(values.difficulty_basic),
    medium: Number(values.difficulty_medium),
    advanced: Number(values.difficulty_advanced),
  };
}

export function difficultyForm(value: unknown, distribution: unknown): DifficultyForm {
  const level = difficultyLevels.find(level => level.value === value)?.value ?? (value === '' ? '' : 'medium');
  const saved = distribution && typeof distribution === 'object' ? distribution as Partial<Distribution> : {};
  const source = level === 'custom' ? saved : presetDistribution(level);
  return {
    difficulty_level: level,
    difficulty_basic: String(source.basic ?? ''),
    difficulty_medium: String(source.medium ?? ''),
    difficulty_advanced: String(source.advanced ?? ''),
  };
}

export function difficultySummary(distribution: Distribution): string {
  return difficultyBands.map(({ key, label }) => `${label} ${distribution[key]}%`).join(' · ');
}
