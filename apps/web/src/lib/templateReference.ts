import type { ConfirmedTemplateRef } from '../types/regionalTemplate';

export function canonicalTemplateReference(value: ConfirmedTemplateRef | null | undefined): ConfirmedTemplateRef | null | undefined {
  if (!value) return value;
  return { template_id: value.template_id, template_version: value.template_version,
    structure_version: value.structure_version, confirmation_id: value.confirmation_id,
    target_region: value.target_region };
}

export function retainVerifiedTemplateSource(saved: ConfirmedTemplateRef | null | undefined,
  previous: ConfirmedTemplateRef | null | undefined): ConfirmedTemplateRef | null | undefined {
  if (!saved || previous?.source_kind !== 'upload') return saved;
  const sameIdentity = (['template_id', 'template_version', 'structure_version', 'confirmation_id'] as const)
    .every(key => saved[key] === previous[key]);
  const sameTarget = (['province_code', 'city_code', 'data_version'] as const)
    .every(key => saved.target_region[key] === previous.target_region[key]);
  return sameIdentity && sameTarget ? { ...saved, source_kind: 'upload' } : saved;
}
