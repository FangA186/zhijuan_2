import { useEffect, useMemo, useRef, useState } from 'react';
import { Sparkles, X } from 'lucide-react';
import { WorkbenchDialog } from './WorkbenchDialog';
import type { DraftPaper, PaperContent, ScoringPlan } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';
import { formatScoreX100 } from '../../lib/scoring';
import { buildScoringGrid } from './scoringGrid';
import { parseEditedScore, previewScoringEdits } from './scoringEdits';
import './scoreAdjustDialog.css';

function manualSkeleton(content: PaperContent): ScoringPlan {
  const questions = content.nodes.filter(n => n.kind === 'question');
  return {
    revision: 0, content_revision: content.revision, status: 'PROPOSED',
    target_total_score_x100: null, source_declared_total_score_x100: null,
    items: questions.map(q => ({
      item_id: `q:${q.node_id}`, kind: 'question', owner_node_ids: [q.node_id],
      points_x100: null, contributes_to_maximum: true, included_in_item_id: null,
      source_evidence: [], status: 'UNRESOLVED',
    })),
  };
}

function resolveActivePlan(paper: DraftPaper, content: PaperContent) {
  const pending = paper.operations.find(item => item.status === 'PROPOSED' && item.intent === 'SCORING');
  const pendingPlan = pending?.proposal && typeof pending.proposal === 'object' && 'plan' in pending.proposal
    ? (pending.proposal as { plan: ScoringPlan }).plan : (pending?.proposal as ScoringPlan | null);
  if (pending && pendingPlan?.items?.length && pendingPlan.content_revision === content.revision) {
    return { plan: pendingPlan, operationId: pending.operation_id, pending: true };
  }
  if (paper.scoring?.revision && paper.scoring.items.length && paper.scoring.content_revision === content.revision
    && paper.scoring.status !== 'STALE') {
    return { plan: paper.scoring, operationId: null, pending: false };
  }
  return { plan: manualSkeleton(content), operationId: null, pending: false };
}

export function ScoreAdjustDialog({ open, onClose, paper, draft }: {
  open: boolean; onClose: () => void; paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>;
}) {
  const content = paper.content;
  const [values, setValues] = useState<Record<string, string>>({});
  const [targetInput, setTargetInput] = useState('');
  const [aiNote, setAiNote] = useState('');
  const [saving, setSaving] = useState(false);
  const [localMsg, setLocalMsg] = useState('');
  const lastPlanKey = useRef('');

  const resolved = useMemo(() => content ? resolveActivePlan(paper, content) : null, [paper, content]);
  const planKey = resolved ? `${content?.revision}:${resolved.operationId || resolved.plan.revision}` : '';

  useEffect(() => {
    if (!open) return;
    if (lastPlanKey.current !== planKey) {
      lastPlanKey.current = planKey;
      setValues({});
      setLocalMsg('');
      const target = resolved?.plan.target_total_score_x100 ?? resolved?.plan.manual_scoring?.target_total_score_x100;
      if (target != null && !targetInput) setTargetInput(formatScoreX100(target));
    }
  }, [open, planKey]);

  if (!content || !resolved) return null;
  const { plan, operationId, pending } = resolved;
  const { overrides, invalid, preview, missing } = previewScoringEdits(plan, values);
  const grid = buildScoringGrid(content, preview);
  const running = paper.operations.some(item => item.intent === 'SCORING'
    && ['QUEUED', 'RUNNING', 'RECONCILING'].includes(item.status));
  const busy = draft.busy || running || saving;

  const customTarget = targetInput.trim() ? parseEditedScore(targetInput) : null;
  const badTarget = Boolean(targetInput.trim()) && (customTarget === null || customTarget <= 0);
  const effectiveTarget = customTarget ?? grid.target_x100;
  const totalMismatch = effectiveTarget !== null && grid.total_x100 !== null && grid.total_x100 !== effectiveTarget;

  const issues: string[] = [...grid.issues];
  if (badTarget) issues.push('目标总分须为正数（最多两位小数）。');
  if (invalid.size) issues.push('请输入最多两位小数的非负分值（例如 2 或 2.5）。');
  else if (missing || grid.total_x100 === null) issues.push('请为所有题目填写分值。');
  if (grid.totalIssue) issues.push(`${grid.totalIssue}（目标 ${formatScoreX100(grid.target_x100!)} 分）`);
  else if (totalMismatch && effectiveTarget !== null && grid.total_x100 !== null) {
    const diff = grid.total_x100 - effectiveTarget;
    issues.push(`当前合计 ${formatScoreX100(grid.total_x100)} 分，与目标 ${formatScoreX100(effectiveTarget)} 分${diff > 0 ? `超出 ${formatScoreX100(diff)}` : `相差 ${formatScoreX100(-diff)}`} 分。`);
  }
  grid.sections.forEach(s => { if (s.issue) issues.push(`${s.title}：${s.issue}`); });

  const canSave = !draft.readOnly && !busy && issues.length === 0 && !missing && invalid.size === 0 && grid.total_x100 !== null;
  const hasChanges = pending || plan.revision === 0 || Object.keys(overrides).length > 0;
  const totalCount = grid.sections.reduce((n, s) => n + s.questionCount, 0);

  const runAiDistribute = async () => {
    if (busy || draft.readOnly) return;
    setLocalMsg('');
    const parts = [
      customTarget ? `目标总分 ${formatScoreX100(customTarget)} 分` : '',
      aiNote.trim(),
    ].filter(Boolean);
    const req = parts.length
      ? `请按以下要求为当前试卷合理分配每题分值：${parts.join('；')}。`
      : '请依据当前试卷题型与题量合理分配每题分值，返回完整评分方案。';
    const ok = await draft.operate('SCORING', req);
    if (ok) { setValues({}); setLocalMsg('AI 正在分配分值，完成后会自动填入下方格子。'); }
  };

  const handleSave = async () => {
    if (!canSave) return;
    if (!hasChanges) { onClose(); return; }
    setSaving(true); setLocalMsg('');
    try {
      const ok = await draft.applyScores(operationId, content.revision, paper.scoring?.revision || 0, overrides);
      if (ok) { setValues({}); onClose(); }
    } finally { setSaving(false); }
  };

  return <WorkbenchDialog className="score-adjust-dialog" title="调整分值" open={open} close={onClose}>
    <div className="sad-shell">
      <header className="sad-head">
        <div className="sad-head-title">
          <h2>调整分值</h2>
          <span className="sad-total-pill">共 {totalCount} 题 · {grid.total_x100 === null ? '待填写' : `${formatScoreX100(grid.total_x100)} 分`}</span>
        </div>
        <button type="button" className="sad-close" aria-label="关闭调整分值" onClick={onClose}><X size={16} /></button>
      </header>
      {!draft.readOnly && <div className="sad-ai-bar">
        <label className="sad-target-wrap">目标总分
          <input type="text" inputMode="decimal" className="sad-target-input" placeholder="如 100"
            value={targetInput} disabled={busy} onChange={e => setTargetInput(e.target.value)} aria-label="目标总分" />
        </label>
        <input type="text" className="sad-ai-input" value={aiNote} disabled={busy}
          onChange={e => setAiNote(e.target.value)} placeholder="补充分配要求（可选，如前4题每题5分）" aria-label="AI分值分配要求" />
        <button type="button" className="sad-ai-btn" disabled={busy} onClick={() => void runAiDistribute()}>
          <Sparkles size={14} aria-hidden="true" />{running ? 'AI 分配中…' : 'AI 一键分布分值'}
        </button>
      </div>}
      <div className="sad-body">
        {running && <p className="sad-status" role="status">AI 正在分配每题分值，请稍候…</p>}
        {!running && localMsg && <p className="sad-status" role="status">{localMsg}</p>}
        {pending && !running && <p className="sad-status" role="status">已填入 AI 分配的分值，可继续手动微调后点击「保存分值」。</p>}
        {draft.error && <ul className="sad-issues" role="alert"><li>{draft.error}</li></ul>}
        {grid.sections.map(section => <section className="sad-section" key={section.id}>
          <h4 className="sad-section-head">
            <span>{section.title}</span>
            <small>{section.questionCount} 题 · {section.calculated_x100 === null ? '待定' : `${formatScoreX100(section.calculated_x100)} 分`}</small>
          </h4>
          <div className="sad-grid">
            {section.cells.map(cell => {
              const raw = Object.hasOwn(values, cell.key) ? values[cell.key]
                : (cell.points_x100 === null ? '' : formatScoreX100(cell.points_x100));
              const isBad = invalid.has(cell.key);
              return <div key={cell.key} className={`sad-cell${isBad ? ' is-invalid' : ''}`}>
                <span className="sad-cell-num">第 {cell.label} 题</span>
                <div className="sad-cell-field">
                  <input type="text" inputMode="decimal" className="sad-cell-input" disabled={draft.readOnly || busy}
                    aria-label={`第${cell.label}题分值`} aria-invalid={isBad || undefined} value={raw} placeholder="0"
                    onChange={e => setValues(prev => ({ ...prev, [cell.key]: e.target.value }))} />
                  <span className="sad-cell-unit">分</span>
                </div>
              </div>;
            })}
          </div>
        </section>)}
        {issues.length > 0 && <ul className="sad-issues" role="alert">
          {[...new Set(issues)].map(issue => <li key={issue}>{issue}</li>)}
        </ul>}
      </div>
      <footer className="sad-foot">
        <div className="sad-foot-summary">
          合计 <strong>{grid.total_x100 === null ? '待完善' : `${formatScoreX100(grid.total_x100)} 分`}</strong>
          {effectiveTarget !== null && !badTarget && <span> / 目标 {formatScoreX100(effectiveTarget)} 分</span>}
        </div>
        <div className="sad-foot-actions">
          <button type="button" className="sad-btn-cancel" onClick={onClose}>取消</button>
          <button type="button" className="sad-btn-save" disabled={!canSave} onClick={() => void handleSave()}>
            {saving ? '保存中…' : '保存分值'}
          </button>
        </div>
      </footer>
    </div>
  </WorkbenchDialog>;
}
