import type { ScoreItem, ScoringPlan } from '../../types/draftPaper';
import { formatScoreX100 } from '../../lib/scoring';

export function known(item: ScoreItem) {
  return item.status === 'KNOWN' && Number.isSafeInteger(item.points_x100) && item.points_x100! >= 0;
}

export function sumKnown(items: ScoreItem[]) {
  if (!items.every(known)) return null;
  const sum = items.reduce((total, item) => total + item.points_x100!, 0);
  return Number.isSafeInteger(sum) ? sum : null;
}

export function scoreDifference(actual: number | null, target: number | null, scope: string, items: ScoreItem[]) {
  if (target === null || actual === target) return '';
  const knownMinimum = items.filter(known).reduce((total, item) => total + item.points_x100!, 0);
  const counted = actual ?? knownMinimum;
  if (counted > target) return `${scope}超出 ${formatScoreX100(counted - target)} 分`;
  return actual === null ? '' : `${scope}还差 ${formatScoreX100(target - actual)} 分`;
}

export function includedLeaves(plan: ScoringPlan, itemId: string): ScoreItem[] {
  const pending = [itemId];
  const visited = new Set<string>();
  const leaves: ScoreItem[] = [];
  while (pending.length) {
    const parent = pending.pop()!;
    if (visited.has(parent)) continue;
    visited.add(parent);
    for (const item of plan.items) {
      if (item.included_in_item_id !== parent) continue;
      if (item.kind === 'subtotal') pending.push(item.item_id);
      else if (item.contributes_to_maximum) leaves.push(item);
    }
  }
  return leaves;
}

export function subtotalValues(plan: ScoringPlan, item: ScoreItem, leaves = includedLeaves(plan, item.item_id)) {
  const diag = plan.calculation?.subtotals?.[item.item_id];
  return {
    declared: diag?.declared_x100 ?? (known(item) ? item.points_x100 : null),
    calculated: diag?.calculated_x100 ?? sumKnown(leaves),
  };
}
