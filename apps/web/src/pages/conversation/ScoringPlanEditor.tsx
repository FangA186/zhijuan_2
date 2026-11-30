import { useState } from 'react';
import type { PaperContent, ScoringPlan } from '../../types/draftPaper';
import { formatScoreX100 } from '../../lib/scoring';
import { buildScoringGrid } from './scoringGrid';
import { previewScoringEdits } from './scoringEdits';
import { pointsLabel, ScoringGridIssues, ScoringGridSections } from './ScoringNumberGrid';

export function ScoringPlanEditor({ content, plan, readOnly, busy, continueDisabled, pending, stale, visible, onLocate, onApply, onNext }: {
  content: PaperContent; plan: ScoringPlan; readOnly: boolean; busy: boolean; pending: boolean; stale: boolean;
  continueDisabled: boolean; visible: boolean; onLocate: (nodeId: string) => void;
  onApply: (overrides: Record<string, number>) => void; onNext: () => void;
}) {
  const [values, setValues] = useState<Record<string, string>>({});
  const { overrides, invalid, preview, missing } = previewScoringEdits(plan, values);
  const grid = buildScoringGrid(content, preview);
  const expiredByContent = plan.content_revision !== content.revision || plan.status === 'STALE';
  const expired = stale || expiredByContent;
  const applyBlocked = grid.sections.some(section => section.issue) || !!grid.totalIssue
    || grid.issues.length > 0 || expired || invalid.size > 0 || missing || grid.total_x100 === null || !plan.items.length;
  const needsApply = !readOnly && (pending || invalid.size > 0 || Object.keys(overrides).length > 0);
  const issues = [...grid.issues];
  if (stale && !expiredByContent) issues.push('评分方案已过期，请重新生成。');
  if (invalid.size) issues.push('请输入最多两位小数的非负分值。');
  else if (missing || grid.total_x100 === null) issues.push('请补齐待定分值。');
  if (grid.totalIssue) issues.push(`${grid.totalIssue} · 目标 ${pointsLabel(grid.target_x100)}`);
  const itemIds = new Set(plan.items.filter(item => item.kind !== 'subtotal').map(item => item.item_id));
  const actual = grid.total_x100 === null ? '待定' : formatScoreX100(grid.total_x100);
  const total = grid.target_x100 === null ? pointsLabel(grid.total_x100)
    : `${actual} / ${formatScoreX100(grid.target_x100)} 分`;
  const onChange = (id: string, value: string | undefined) => setValues(previous => {
    const next = { ...previous };
    if (value === undefined) delete next[id];
    else next[id] = value;
    return next;
  });
  return <>
    <ScoringGridSections grid={grid} onLocate={onLocate}
      edits={readOnly || expired ? undefined : { values, invalid, onChange, itemIds, disabled: busy }} />
    <ScoringGridIssues issues={issues} />
    <div className="score-grid-footer">
      <div className="score-grid-total"><span>合计</span><strong>{total}</strong></div>
      {visible && <button type="button" className="draft-primary" disabled={needsApply ? busy || applyBlocked : continueDisabled}
        onClick={needsApply ? () => onApply(overrides) : onNext}>
        {needsApply ? '应用并继续 →' : '下一步：定稿下载 →'}
      </button>}
    </div>
  </>;
}
