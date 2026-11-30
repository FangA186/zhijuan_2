import type { TextbookSummary } from '../../types/spec';
export const dimensions = [
  ['zxxxd', '学段'], ['zxxnj', '年级'], ['zxxxk', '学科'],
  ['zxxbb', '版本'], ['zxxcc', '册次'], ['zxxxjjc', '新旧教材'],
] as const;
export type CatalogueFilters = Record<string, string>;
export function dimensionValues(item: TextbookSummary, key: string): string[] {
  const names = item.tag_list?.filter(tag => tag.tag_dimension_id === key).map(tag => tag.tag_name) || [];
  return [...new Set(names.length ? names : [item.dims?.[key]?.name || '__missing__'])];
}
export function cascadeOptions(items: TextbookSummary[], filters: CatalogueFilters, index: number) {
  const candidates = items.filter(item => dimensions.slice(0, index).every(([key]) => !filters[key] || dimensionValues(item, key).includes(filters[key])));
  return [...new Set(candidates.flatMap(item => dimensionValues(item, dimensions[index][0])))].sort((a,b) => a.localeCompare(b,'zh-CN',{numeric:true}));
}
export function changeFilter(filters: CatalogueFilters, index: number, value: string) {
  return Object.fromEntries(dimensions.map(([key], i) => [key, i < index ? filters[key] || '' : i === index ? value : '']));
}
export function filterCatalogue(items: TextbookSummary[], filters: CatalogueFilters, query: string) {
  const normalize = (value: string) => value.normalize('NFKC').toLowerCase().replace(/\s+/g,'');
  const terms = query.split(/[\s,，、]+/).filter(Boolean).map(normalize);
  return items.filter(item => dimensions.every(([key]) => !filters[key] || dimensionValues(item,key).includes(filters[key]))
    && terms.every(term => normalize([item.title,...dimensions.flatMap(([key]) => dimensionValues(item,key))].join(' ')).includes(term)));
}
