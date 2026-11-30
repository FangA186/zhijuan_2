import type { RequirementsInterpretation } from '../../types/requirements';
import type { GuidanceFields } from './guidanceFacts';
export function interpretedFields(result: RequirementsInterpretation | null | undefined, fallback: GuidanceFields): GuidanceFields {
  if (!result?.values) return fallback;
  const raw = result.values;
  const scope = raw.taught_scope as { topics?: string[] } | undefined;
  return { ...fallback,
    ...Object.fromEntries(['title', 'subject_label', 'grade_label', 'textbook', 'module', 'region', 'purpose'].map(key => [key, String(raw[key] ?? fallback[key as keyof GuidanceFields])])),
    duration_minutes: String(raw.duration_minutes ?? fallback.duration_minutes),
    total_score: typeof raw.total_score_x100 === 'number' ? String(raw.total_score_x100 / 100) : fallback.total_score,
    scope: scope?.topics?.join('\n') || fallback.scope };
}

export function sameRequirements(a: unknown, b: unknown): boolean {
  const canonical = (value: unknown): unknown => Array.isArray(value) ? value.map(canonical)
    : value && typeof value === 'object' ? Object.fromEntries(Object.entries(value).sort(([a], [b]) => a.localeCompare(b)).map(([k, v]) => [k, canonical(v)])) : value;
  return JSON.stringify(canonical(a)) === JSON.stringify(canonical(b));
}
