import type { TextbookSummary } from '../../types/spec';
import { dimensionValues } from './textbookCascade';

const GRADE_ORDER = ['一年级', '二年级', '三年级', '四年级', '五年级', '六年级', '七年级', '八年级', '九年级', '高一', '高二', '高三'];
const CN_NUM: Record<string, number> = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 七: 7, 八: 8, 九: 9, 十: 10 };

export function sortGrades(a: string, b: string): number {
  const ia = GRADE_ORDER.indexOf(a), ib = GRADE_ORDER.indexOf(b);
  if (ia >= 0 && ib >= 0) return ia - ib;
  if (ia >= 0) return -1;
  if (ib >= 0) return 1;
  return a.localeCompare(b, 'zh-CN', { numeric: true });
}

function moduleRank(label: string): [number, number, string] {
  const bucket = label.startsWith('选择性必修') ? 1 : label.startsWith('必修') ? 0 : label.startsWith('选修') ? 2
    : /上册|下册|全一册/.test(label) ? 3 : 4;
  const numMatch = label.match(/第?([一二三四五六七八九十]|\d+)册?/);
  let sub = 99;
  if (numMatch) sub = CN_NUM[numMatch[1]] ?? Number(numMatch[1]);
  else if (label.includes('上册') || label.includes('（上）')) sub = 1;
  else if (label.includes('中册')) sub = 2;
  else if (label.includes('下册') || label.includes('（下）')) sub = 3;
  else if (label.includes('全一册') || label.includes('全册')) sub = 4;
  return [bucket, sub, label];
}

export function sortModules(a: string, b: string): number {
  const ra = moduleRank(a), rb = moduleRank(b);
  if (ra[0] !== rb[0]) return ra[0] - rb[0];
  if (ra[1] !== rb[1]) return ra[1] - rb[1];
  return a.localeCompare(b, 'zh-CN', { numeric: true });
}

export function dimOptions(items: TextbookSummary[], dim: string): string[] {
  const unique = [...new Set(items.flatMap(m => dimensionValues(m, dim)).filter(v => v !== '__missing__'))];
  if (dim === 'zxxnj') return unique.sort(sortGrades);
  if (dim === 'zxxcc') return unique.sort(sortModules);
  return unique.sort((a, b) => a.localeCompare(b, 'zh-CN'));
}

export function resolveBatchGroups(items: TextbookSummary[], filters: {
  stage: string; subject: string; term: string; edition: string;
}) {
  const basePool = items.filter(m =>
    (!filters.stage || dimensionValues(m, 'zxxxd').includes(filters.stage))
    && (!filters.subject || dimensionValues(m, 'zxxxk').includes(filters.subject))
    && (!m.chapter_status || m.chapter_status === 'OK')
  );
  const hasGrades = dimOptions(basePool, 'zxxnj').length > 0;
  const groupDim = hasGrades ? 'zxxnj' : 'zxxcc';
  const terms = hasGrades ? dimOptions(basePool, 'zxxcc') : [];
  const editions = dimOptions(basePool, 'zxxbb');
  const activeTerm = hasGrades && filters.term && terms.includes(filters.term) ? filters.term : '';
  const activeEdition = filters.edition && editions.includes(filters.edition) ? filters.edition : '';
  const pool = basePool.filter(m =>
    (!activeTerm || dimensionValues(m, 'zxxcc').includes(activeTerm))
    && (!activeEdition || dimensionValues(m, 'zxxbb').includes(activeEdition))
  );
  const groups = dimOptions(pool, groupDim);
  const sortKey = groupDim === 'zxxnj' ? sortGrades : sortModules;
  return { hasGrades, groupDim, terms, editions, activeTerm, activeEdition, pool, groups, sortKey };
}

export function bookMetaText(m: TextbookSummary): string {
  const parts = [
    m.dims?.zxxbb?.name,
    m.dims?.zxxxjjc?.name,
    m.chapter_status === 'OK' ? `${m.chapter_count} 个目录节点` : undefined,
  ].filter(Boolean);
  return parts.join(' · ') || '整册教材';
}
