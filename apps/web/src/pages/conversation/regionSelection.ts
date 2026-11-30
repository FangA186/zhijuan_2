import type { RegionCatalog } from '../../types/regionalTemplate';

export function resolveRegionLabel(catalog: RegionCatalog, label: string) {
  const matches = catalog.provinces.flatMap(province => province.cities
    .filter(city => label === province.name + city.name || label === city.name)
    .map(city => ({ province: province.code, city: city.code })));
  if (matches.length === 1) return matches[0];
  return { province: catalog.provinces.find(province => province.name === label)?.code || '', city: '' };
}
