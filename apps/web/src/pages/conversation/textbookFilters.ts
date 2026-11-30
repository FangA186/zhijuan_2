import type { TextbookSummary } from '../../types/spec';

const field = (item: TextbookSummary, name: string) => item.dims?.[name]?.name || '';
const normalized = (value: string) => value.normalize('NFKC').toLowerCase().replace(/\s+/g, '');
export function gradeKey(item: TextbookSummary) {
  return JSON.stringify([field(item, 'zxxxd') || '未标学段', field(item, 'zxxnj') || '未标年级']);
}
export function gradeOptions(items: TextbookSummary[]) {
  const options = new Map<string, string>();
  for (const item of items) {
    const key = gradeKey(item);
    const [stage, grade] = JSON.parse(key) as [string, string];
    options.set(key, `${stage} · ${grade}`);
  }
  return [...options].sort((a, b) => a[1].localeCompare(b[1], 'zh-CN'));
}
export function subjectKey(item: TextbookSummary) { return field(item, 'zxxxk') || '未标学科'; }
export function subjectOptions(items: TextbookSummary[]) {
  return [...new Set(items.map(subjectKey))].sort((a, b) => a.localeCompare(b, 'zh-CN'));
}
export function filterTextbooks(items: TextbookSummary[], query: string, grade: string, edition: string, subject = '') {
  const terms = query.trim().split(/[\s,，、]+/).filter(Boolean).map(normalized);
  return items.filter(item => {
    if (grade && gradeKey(item) !== grade) return false;
    if (edition && field(item, 'zxxbb') !== edition) return false;
    if (subject && subjectKey(item) !== subject) return false;
    const fields = [item.title, ...Object.values(item.dims || {}).map(value => value.name || '')].map(normalized);
    return terms.every(term => fields.some(value => value.includes(term)));
  });
}
