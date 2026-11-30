import type { ExamSpec } from '../../../types/spec';
import type { RegionCatalog, RegionSelection } from '../../../types/regionalTemplate';

export const REGION_KEY = 'zhijuan_template_target_region';
export const UPLOAD_KEY = 'zhijuan_uploaded_template_id';
export const SOURCE_KEY = 'zhijuan_confirmed_template_source';

export function readRegion(spec: ExamSpec): RegionSelection {
  try {
    const saved = JSON.parse(localStorage.getItem(REGION_KEY) || 'null');
    if (saved && typeof saved.province_code === 'string') return saved;
  } catch { /* use the region stored with the exam spec */ }
  if (typeof spec.region === 'object' && spec.region) return spec.region;
  return { province_code: '', city_code: '', data_version: '' };
}

export function regionName(catalog: RegionCatalog | null, code: string, cityCode?: string): string {
  const province = catalog?.provinces.find(item => item.code === code);
  return [province?.name, province?.cities.find(city => city.code === cityCode)?.name].filter(Boolean).join(' ');
}

export function currentRegion(region: RegionSelection): RegionSelection | null {
  return region.province_code && region.city_code && region.data_version ? region : null;
}

export function sameRegion(a: RegionSelection, b: RegionSelection): boolean {
  return a.province_code === b.province_code && a.city_code === b.city_code && a.data_version === b.data_version;
}

export function hasConfirmedTemplateContext(spec: ExamSpec): boolean {
  return typeof spec.region === 'object' && !!spec.region && !!spec.region.province_code && !!spec.region.city_code && !!spec.region.data_version &&
    spec.confirmed_template?.source_kind === 'upload' && sameRegion(spec.region, spec.confirmed_template.target_region);
}
