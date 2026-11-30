import type { ScoreItem, ScoringPlan } from '../../types/draftPaper';
import { known } from './scoringGridTotals';

export function parseEditedScore(value: string): number | null {
  const score = value.trim();
  if (!/^(?:\d+(?:\.\d{0,2})?|\.\d{1,2})$/.test(score)) return null;
  const [whole, fraction = ''] = score.split('.');
  const points = Number(whole) * 100 + Number(fraction.padEnd(2, '0'));
  return Number.isSafeInteger(points) ? points : null;
}

function setPoints(item: ScoreItem, value: number | null): ScoreItem {
  return { ...item, points_x100: value, status: value === null ? 'UNRESOLVED' : 'KNOWN' };
}

export function previewScoringEdits(plan: ScoringPlan, edits: Record<string, string>) {
  const overrides: Record<string, number> = {};
  const invalid = new Set<string>();
  const items = plan.items.map(item => {
    if (item.kind === 'subtotal' || !Object.hasOwn(edits, item.item_id)) return item;
    const points = parseEditedScore(edits[item.item_id]);
    if (points === null) invalid.add(item.item_id);
    else if (item.points_x100 !== points || item.status !== 'KNOWN') overrides[item.item_id] = points;
    return setPoints(item, points);
  });
  const byId = new Map(items.map(item => [item.item_id, item]));
  const derived = plan.manual_scoring?.derived_subtotals || {};
  const calculated = items.map(item => {
    if (!Object.hasOwn(derived, item.item_id)) return item;
    let total = 0;
    for (const id of derived[item.item_id]) {
      const child = byId.get(id);
      if (!child || !known(child)) return setPoints(item, null);
      total += child.points_x100!;
    }
    return setPoints(item, Number.isSafeInteger(total) ? total : null);
  });
  return { overrides, invalid,
    preview: { ...plan, items: calculated, calculation: undefined },
    missing: calculated.some(item => item.kind !== 'subtotal' && !known(item)) };
}
