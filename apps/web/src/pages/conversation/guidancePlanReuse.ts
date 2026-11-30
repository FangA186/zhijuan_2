import type { WorkbenchGuidance } from '../../types/conversation';
import { guidanceFacts, type GuidanceFields } from './guidanceFacts';

function normalized(key: keyof GuidanceFields, value: string): unknown {
  if (key === 'duration_minutes' || key === 'total_score') return Number(value);
  if (key === 'scope') return value.split(/[、，,\n]/).map(item => item.trim()).filter(Boolean);
  if (key === 'region') return value.replace(/\s/g, '');
  return value.trim();
}
export function guidanceRequirementsChanged(values: GuidanceFields, guidance: WorkbenchGuidance,
  chosenMaterialId?: string, structuredScope = false): boolean {
  const confirmed = guidanceFacts(guidance);
  if ((Object.keys(confirmed) as (keyof GuidanceFields)[]).filter(key=>!structuredScope || key!=='scope').some(key =>
    JSON.stringify(normalized(key, values[key])) !== JSON.stringify(normalized(key, confirmed[key])))) return true;
  const oldMaterialId = guidance.known_values?.material_id;
  return Boolean(chosenMaterialId && typeof oldMaterialId === 'string' && chosenMaterialId !== oldMaterialId);
}
