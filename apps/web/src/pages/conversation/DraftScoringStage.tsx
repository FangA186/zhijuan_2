import { useEffect, useRef, useState } from 'react';
import type { DraftPaper } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';
import { ScoringPlanEditor } from './ScoringPlanEditor';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import { unwrapScoringPlan } from './scoringGrid';

function scoringChoices(paper: DraftPaper) {
  const pending = paper.operations.filter(item => item.status === 'PROPOSED' && item.intent === 'SCORING');
  const applied = paper.scoring?.revision && paper.scoring.items.length ? paper.scoring : null;
  const choices = pending.map((item, index) => ({
    key: item.operation_id, operationId: item.operation_id,
    label: pending.length > 1 ? `待应用评分方案 ${index + 1}` : '待应用评分方案',
    plan: unwrapScoringPlan(item.proposal), stale: item.base_scoring_revision !== (paper.scoring?.revision || 0),
  }));
  return [...choices, ...(applied ? [{ key: `applied:${applied.revision}`, operationId: null,
    label: '已应用评分方案', plan: applied, stale: false }] : [])];
}

export function DraftScoringStage({ draft, onBack, onNext }: {
  draft: ReturnType<typeof useDraftPaper>; onBack: () => void; onNext: () => void;
}) {
  const [selectedPlan, setSelectedPlan] = useState<string | null>(null);
  const applying = useRef(false);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const paper = draft.paper;
  if (!paper?.content) return <p>请先生成试卷初稿。</p>;
  const content = paper.content;
  const choices = scoringChoices(paper);
  const active = choices.find(choice => choice.key === selectedPlan) || choices[0];
  const scoringRunning = paper.operations.some(item => item.intent === 'SCORING'
    && ['QUEUED', 'RUNNING', 'RECONCILING'].includes(item.status));
  const scoringFailed = paper.operations.find(item => item.intent === 'SCORING')?.status === 'FAILED';
  const running = paper.operations.some(item => ['QUEUED', 'RUNNING', 'RECONCILING'].includes(item.status));
  const busy = draft.busy || running;
  const applyAndContinue = async (operationId: string | null, overrides: Record<string, number>) => {
    if (busy || applying.current) return;
    applying.current = true;
    try {
      const saved = await draft.applyScores(operationId, content.revision, paper.scoring?.revision || 0, overrides);
      if (saved && mounted.current) { setSelectedPlan(null); onNext(); }
    } finally {
      applying.current = false;
    }
  };
  const locate = (id: string) => {
    draft.setSelected([id]);
    onBack();
    requestAnimationFrame(() => document.querySelector(`[data-node-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: 'center' }));
  };
  return <div className="draft-stage-panel scoring-stage">
    <h2>分值设置</h2>
    <section className="scoring-plan-card" aria-labelledby="scoring-plan-heading">
      <header className="scoring-plan-header">
        <h3 id="scoring-plan-heading">评分方案</h3>
        {choices.length > 1 && <WorkbenchSelect className="score-plan-select" ariaLabel="评分方案" value={active.key}
          disabled={draft.busy} options={choices.map(choice => ({ value: choice.key, label: choice.label }))}
          onChange={setSelectedPlan} />}
        {choices.length === 1 && <span className="score-plan-status">{active.operationId ? '待应用' : '已应用'}</span>}
      </header>
      {draft.error && <p className="draft-error" role="alert">{draft.error}</p>}
      {scoringRunning && <p className="score-task-status" role="status">正在生成评分方案…</p>}
      {!draft.error && scoringFailed && <p className="score-task-status" role="alert">评分方案生成失败，请重试。</p>}
      {choices.map(({ key, operationId, plan, stale }) => <div key={`${content.revision}:${key}`} hidden={active.key !== key}>
        {plan ? <ScoringPlanEditor content={content} plan={plan} stale={stale} onLocate={locate} onNext={onNext}
          pending={!!operationId} readOnly={draft.readOnly} busy={busy} continueDisabled={draft.busy} visible={active.key === key}
          onApply={overrides => void applyAndContinue(operationId, overrides)} />
          : <p className="score-task-status" role="alert">评分明细不可用，请重新加载。</p>}
      </div>)}
      {!choices.length && !scoringRunning && <p className="score-task-status">暂无评分方案</p>}
      {!active?.plan && <div className="score-grid-footer score-grid-footer-empty">
        <button type="button" className="draft-primary" disabled={draft.busy || (!draft.readOnly && !!active)}
          onClick={onNext}>{!draft.readOnly && active ? '应用并继续 →' : '下一步：定稿下载 →'}</button>
      </div>}
    </section>
    {!draft.readOnly && <ScoreRequirements key={content.revision} draft={draft} busy={busy} applied={!!paper.scoring?.revision}
      open={!choices.length} onSubmitted={() => setSelectedPlan(null)} />}
    <div className="draft-stage-navigation">
      <button type="button" className="draft-secondary" onClick={onBack}>返回初稿</button>
    </div>
  </div>;
}

function ScoreRequirements({ draft, busy, applied, open, onSubmitted }: {
  draft: ReturnType<typeof useDraftPaper>; busy: boolean; applied: boolean; open: boolean; onSubmitted: () => void;
}) {
  const [instruction, setInstruction] = useState('');
  const submit = async () => {
    const request = instruction.trim() || '请依据当前试卷和已有要求提出评分方案；没有目标总分时明确说明建议，等待我确认。';
    if (await draft.operate('SCORING', request)) { setInstruction(''); onSubmitted(); }
  };
  return <details className="score-requirements" open={open || undefined}>
    <summary>评分要求</summary>
    <textarea aria-label="评分要求（可选）" value={instruction} rows={2} disabled={busy}
      onChange={event => setInstruction(event.target.value)} placeholder="例如：总分100分，单选每题2分" />
    <button type="button" className="draft-secondary" disabled={busy || !draft.paper?.scoring} onClick={() => void submit()}>
      {applied ? '调整评分方案' : '生成评分方案'}
    </button>
  </details>;
}
