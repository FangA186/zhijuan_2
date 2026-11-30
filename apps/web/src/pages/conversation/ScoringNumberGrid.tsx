import { useState, useRef } from 'react';
import type { PaperContent, ScoringPlan } from '../../types/draftPaper';
import { formatScoreX100 } from '../../lib/scoring';
import { buildScoringGrid, type ScoreCell, type ScoreGrid } from './scoringGrid';
import './scoringGrid.css';

export function pointsLabel(points: number | null) {
  return points === null ? '待定' : `${formatScoreX100(points)}分`;
}

interface ScoreEdits {
  values: Record<string, string>;
  invalid: Set<string>;
  onChange: (id: string, value: string | undefined) => void;
  itemIds: ReadonlySet<string>;
  disabled: boolean;
}

function ScoreNumberCell({ cell, edits, onLocate }: {
  cell: ScoreCell; edits?: ScoreEdits; onLocate?: (nodeId: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const initial = useRef<string | undefined>(undefined);
  const raw = edits && Object.hasOwn(edits.values, cell.key) ? edits.values[cell.key] : undefined;
  const invalid = !!edits?.invalid.has(cell.key);
  const canEdit = edits?.itemIds.has(cell.key);
  const question = cell.nodeIds.length ? `第${cell.label}题` : cell.label;
  const points = invalid ? (raw || '待定') : `${cell.merged ? '共' : ''}${pointsLabel(cell.points_x100)}`;
  const number = onLocate && cell.nodeIds.length
    ? <button type="button" className="score-cell-number" aria-label={`定位${question}`} onClick={() => onLocate(cell.nodeIds[0])}>{cell.label}</button>
    : <span className="score-cell-number">{cell.label}</span>;
  const closeAndFocus = () => {
    setEditing(false);
    requestAnimationFrame(() => button.current?.focus());
  };
  return <div className={`score-cell${invalid ? ' is-invalid' : ''}${cell.bonus ? ' is-bonus' : ''}`}>
    {number}
    {edits && canEdit ? editing ? <input type="text" inputMode="decimal" className="score-cell-input"
      aria-label={`${question}分值`} aria-invalid={invalid || undefined} disabled={edits.disabled}
      ref={element => {
        if (element && document.activeElement !== element) { element.focus(); element.select(); }
      }} value={raw ?? (cell.points_x100 === null ? '' : formatScoreX100(cell.points_x100))}
      onChange={event => edits.onChange(cell.key, event.target.value)} onBlur={() => setEditing(false)}
      onKeyDown={event => {
        if (event.key !== 'Escape' && event.key !== 'Enter') return;
        event.preventDefault();
        if (event.key === 'Escape') edits.onChange(cell.key, initial.current);
        closeAndFocus();
      }} /> : <button type="button" ref={button} disabled={edits.disabled} className="score-cell-points"
      aria-label={`修改${question}分值`} title={`${points} · 修改${question}分值`} onClick={() => {
        initial.current = raw;
        setEditing(true);
      }}>{points}</button> : <span className="score-cell-points">{points}</span>}
    {cell.bonus && <small>附加</small>}
  </div>;
}

export function ScoringGridSections({ grid, edits, onLocate }: {
  grid: ScoreGrid; edits?: ScoreEdits; onLocate?: (nodeId: string) => void;
}) {
  if (!grid.sections.length && !grid.extras.length) return <p className="score-grid-empty">当前初稿还没有可评分的题目。</p>;
  const renderCells = (cells: ScoreCell[]) => <div className="score-number-grid">
    {cells.map(cell => <ScoreNumberCell key={cell.key} cell={cell} edits={edits} onLocate={onLocate} />)}
  </div>;
  return <div className="score-grid">
    {grid.sections.map(section => <section className="score-section" key={section.id}>
      <h4><span>{section.title}</span><small>{section.questionCount}题 · {pointsLabel(section.calculated_x100)}</small></h4>
      {section.cells.length ? renderCells(section.cells) : <p className="score-grid-empty">暂无题目</p>}
      {section.issue && <p className="score-grid-issue">
        {section.issue} · 目标 {pointsLabel(section.declared_x100)}
      </p>}
    </section>)}
    {grid.extras.length > 0 && <section className="score-section">
      <h4><span>其他评分项</span><small>{grid.extras.length}项</small></h4>{renderCells(grid.extras)}
    </section>}
  </div>;
}

export function ScoringGridIssues({ issues }: { issues: string[] }) {
  return issues.length > 0 && <ul className="score-grid-issues" aria-live="polite">
    {[...new Set(issues)].map(issue => <li key={issue}>{issue}</li>)}
  </ul>;
}

// Used by the general paper operation panel for non-stage proposal summaries.
export function ScoringNumberGrid({ content, plan }: { content: PaperContent | null; plan: ScoringPlan }) {
  const grid = buildScoringGrid(content, plan);
  return <>
    <ScoringGridSections grid={grid} />
    <div className="score-grid-total"><span>合计</span><strong>{pointsLabel(grid.total_x100)}</strong></div>
    <ScoringGridIssues issues={[...grid.issues, ...(grid.totalIssue ? [grid.totalIssue] : [])]} />
  </>;
}
