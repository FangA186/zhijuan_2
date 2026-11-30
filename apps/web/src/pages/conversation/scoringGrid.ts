import type { PaperContent, ScoreItem, ScoringPlan } from '../../types/draftPaper';
import { formatScoreX100 } from '../../lib/scoring';
import { fullQuestionNumber, outlineSections, questionOwner, sectionTitle, shortNodeLabel } from './paperOutline';
import { includedLeaves, known, scoreDifference, subtotalValues, sumKnown } from './scoringGridTotals';

export interface ScoreCell {
  key: string;
  label: string;
  points_x100: number | null;
  nodeIds: string[];
  merged: boolean;
  bonus: boolean;
}
export interface ScoreSection {
  id: string;
  title: string;
  declared_x100: number | null;
  calculated_x100: number | null;
  issue: string;
  questionCount: number;
  cells: ScoreCell[];
}
export interface ScoreGrid {
  sections: ScoreSection[];
  extras: ScoreCell[];
  total_x100: number | null;
  totalIssue: string;
  target_x100: number | null;
  issues: string[];
}

/** 兼容直接 plan 与历史上包一层 { plan } 的提案格式。 */
export function unwrapScoringPlan(proposal: unknown): ScoringPlan | null {
  const source = proposal as (ScoringPlan & { plan?: ScoringPlan }) | null | undefined;
  const plan = source?.plan || source;
  return plan && Array.isArray(plan.items) ? plan : null;
}

function missingCell(entry: { id: string; label: string }, points_x100: number | null): ScoreCell {
  return { key: `missing:${entry.id}`, label: entry.label, points_x100, nodeIds: [entry.id], merged: false, bonus: false };
}

/** 按卷面题号把评分项排成章节网格；只读，不改动方案或内容。 */
export function buildScoringGrid(content: PaperContent | null, plan: ScoringPlan): ScoreGrid {
  const byId = new Map((content?.nodes || []).map(node => [node.node_id, node]));
  const suppliedSections = new Map(plan.manual_scoring?.sections.map(section => [section.node_id, section]));
  const subtotalOf = new Map<string, ScoreItem>();
  for (const item of plan.items) {
    if (item.kind !== 'subtotal') continue;
    for (const id of item.owner_node_ids) subtotalOf.set(id, item);
  }
  const issues = [...(plan.manual_scoring?.issues || [])];
  if (content && plan.content_revision !== content.revision) {
    issues.push(`评分方案对应内容 v${plan.content_revision}，当前内容 v${content.revision}；请重新生成后再应用。`);
  } else if (plan.status === 'STALE') {
    issues.push('评分方案已过期，请重新生成。');
  }
  const anchorOf = (id: string) => (content ? questionOwner(content, id) : undefined);
  const groups = content ? outlineSections(content) : [];
  const anchorSection = new Map<string, string>();
  for (const group of groups) {
    for (const question of group.questions) {
      anchorSection.set(question.node.node_id, group.root.node_id);
      question.subquestions.forEach(sub => anchorSection.set(sub.node_id, group.root.node_id));
    }
  }
  const used = new Set<string>();
  const sections: ScoreSection[] = [];
  for (const group of groups) {
    const entries: { id: string; label: string; parent: string | null }[] = [];
    const subIndexes = new Map<string, number[]>();
    for (const question of group.questions) {
      const number = question.node.number_label || '·';
      entries.push({ id: question.node.node_id, label: number, parent: null });
      const subs: number[] = [];
      for (const sub of question.subquestions) {
        entries.push({ id: sub.node_id, label: fullQuestionNumber(question.node.number_label, sub.number_label),
          parent: question.node.node_id });
        subs.push(entries.length - 1);
      }
      if (subs.length) subIndexes.set(question.node.node_id, subs);
    }
    const position = new Map(entries.map((entry, index) => [entry.id, index]));
    const slots: (ScoreCell | null)[] = entries.map(() => null);
    const slotItem = new Map<number, ScoreItem>();
    const covered = new Set<number>();
    for (const item of plan.items) {
      if (item.kind === 'subtotal') continue;
      const direct = item.owner_node_ids.some(id => {
        const node = byId.get(id);
        return node ? ['question', 'subquestion'].includes(node.kind) : false;
      });
      // 独立评分项挂在段落等非题号节点上时单独展示，不并入该题分值。
      if (item.kind === 'independent' && !direct) continue;
      const anchors = new Set<string>();
      for (const id of item.owner_node_ids) {
        const owner = anchorOf(id);
        if (owner && position.has(owner.node_id)) anchors.add(owner.node_id);
      }
      if (!anchors.size) continue;
      const indexes = [...anchors].map(id => position.get(id)!).sort((a, b) => a - b);
      const first = indexes[0];
      if (slots[first]) {
        if (direct) issues.push(`第${entries[first].label}题有重复评分项，请核对方案`);
        continue;
      }
      used.add(item.item_id);
      slots[first] = { key: item.item_id, label: indexes.map(index => entries[index].label).join('、'),
        points_x100: known(item) ? item.points_x100 : null, nodeIds: indexes.map(index => entries[index].id),
        merged: indexes.length > 1, bonus: item.kind === 'bonus' };
      slotItem.set(first, item);
      indexes.slice(1).forEach(index => covered.add(index));
    }
    entries.forEach((entry, index) => {
      if (slots[index] || covered.has(index)) return;
      if (entry.parent === null) {
        if ((subIndexes.get(entry.id) || []).some(sub => slots[sub])) return;
        const subtotal = subtotalOf.get(entry.id);
        slots[index] = missingCell(entry, subtotal && known(subtotal) ? subtotal.points_x100 : null);
        return;
      }
      const parentIndex = position.get(entry.parent);
      if (parentIndex !== undefined && covered.has(parentIndex)) return;
      const parentItem = parentIndex !== undefined ? slotItem.get(parentIndex) : undefined;
      if (parentItem && parentItem.kind !== 'subtotal') return;
      slots[index] = missingCell(entry, null);
    });
    const cells = slots.filter((cell): cell is ScoreCell => cell !== null);
    const title = sectionTitle(group.root.text);
    const sectionItem = subtotalOf.get(group.root.node_id);
    const supplied = suppliedSections.get(group.root.node_id);
    const itemIds = new Set(supplied?.item_ids);
    const contributors = supplied ? plan.items.filter(item => itemIds.has(item.item_id))
      : sectionItem ? includedLeaves(plan, sectionItem.item_id)
      : plan.items.filter(item => item.kind !== 'subtotal' && item.contributes_to_maximum
        && item.owner_node_ids.some(id => anchorSection.get(anchorOf(id)?.node_id || '') === group.root.node_id));
    const values = supplied ? { declared: supplied.target_x100, calculated: sumKnown(contributors) }
      : sectionItem ? subtotalValues(plan, sectionItem, contributors) : {
      declared: null,
      calculated: contributors.length === 0 ? null : sumKnown(contributors),
    };
    const issue = scoreDifference(values.calculated, values.declared, '本大题', contributors);
    if (cells.length || sectionItem || supplied) sections.push({ id: group.root.node_id, title,
      declared_x100: values.declared, calculated_x100: values.calculated, issue, questionCount: group.questions.length, cells });
  }
  for (const item of plan.items) {
    if (item.kind !== 'subtotal') continue;
    const owners = item.owner_node_ids.map(id => byId.get(id));
    if (owners.some(node => node?.kind === 'section') || Object.hasOwn(plan.manual_scoring?.derived_subtotals || {}, item.item_id)) continue;
    const { declared, calculated } = subtotalValues(plan, item);
    if (declared === null || calculated === null || declared === calculated) continue;
    const numbers = owners.flatMap(node => node?.number_label ? [node.number_label] : []);
    issues.push(`${numbers.length ? `第${numbers.join('、')}题` : '一项评分小计'}：小计 ${formatScoreX100(declared)} 分，逐小题合计 ${formatScoreX100(calculated)} 分`);
  }
  const extras: ScoreCell[] = [];
  for (const item of plan.items) {
    if (item.kind === 'subtotal' || used.has(item.item_id)) continue;
    const owners = item.owner_node_ids.map(id => byId.get(id));
    extras.push({ key: item.item_id, points_x100: known(item) ? item.points_x100 : null,
      label: owners.map(node => shortNodeLabel(node)).filter(Boolean).join('、') || '未关联题号',
      nodeIds: owners.flatMap(node => node ? [node.node_id] : []), merged: false, bonus: item.kind === 'bonus' });
  }
  const counted = plan.items.filter(item => item.contributes_to_maximum
    && (['question', 'independent'].includes(item.kind) || item.kind === 'bonus'));
  const total_x100 = sumKnown(counted);
  const target = plan.manual_scoring ? plan.manual_scoring.target_total_score_x100 : plan.target_total_score_x100;
  return { sections, extras, total_x100, target_x100: target,
    totalIssue: scoreDifference(total_x100, target, '总分', counted), issues };
}
