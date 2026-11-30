import { useState } from 'react';
import type { BatchManifest } from '../../types/batchManifest';
import { formatOverridesSummary } from './batchDraftHelpers';
import { BatchRunPanel } from './BatchRunPanel';
import type { BatchRunController } from './useBatchRun';

export function BatchGenerationSummary({ manifest, batchRun, readOnly = false, onBack, onOpenSession }: {
  manifest: BatchManifest;
  batchRun?: BatchRunController;
  readOnly?: boolean;
  onBack: () => void;
  onOpenSession?: (sessionId: string) => void;
}) {
  const [budgetTokens, setBudgetTokens] = useState('200000');
  const [reopening, setReopening] = useState(false);
  const activeRun = batchRun?.latest && batchRun.latest.manifest_revision === manifest.manifest_revision ? batchRun.latest : null;

  if (activeRun && !reopening && batchRun && onOpenSession) {
    return <BatchRunPanel
      run={activeRun}
      busy={batchRun.busy}
      readOnly={readOnly}
      error={batchRun.error}
      onBack={onBack}
      onOpenSession={onOpenSession}
      onCancelRemaining={() => void batchRun.cancelRemaining()}
      onRetryItem={itemId => void batchRun.retryItem(itemId)}
      onReopen={() => setReopening(true)}
    />;
  }

  const modeLabel = manifest.mode === 'parallel_ab' ? 'A/B 平行卷' : manifest.mode === 'mixed_groups' ? '多组混合出卷' : '分单元出卷';
  const totalScore = typeof manifest.common_values.target_total_score_x100 === 'number'
    ? `${manifest.common_values.target_total_score_x100 / 100} 分` : '未指定';
  const parsedBudget = Number(budgetTokens);
  const validBudget = Number.isInteger(parsedBudget) && parsedBudget >= 1000 && parsedBudget <= 50_000_000;
  const canStart = Boolean(batchRun) && !readOnly && !batchRun?.busy && manifest.ready_for_generation && !manifest.stale && validBudget;

  return <div className="six-stage">
    <header className="six-heading"><h2>开始出题 · 多卷清单</h2></header>
    {manifest.stale && <p role="alert" className="draft-error">{manifest.stale_reason || '材料已变化，请返回考试设置重新保存。'}</p>}
    <section className="six-exam-summary">
      <h3>{modeLabel}（共 {manifest.rows.length} 套）</h3>
      <dl>
        <dt>公共卷名</dt><dd>{String(manifest.common_values.title || '新试卷')}</dd>
        <dt>公共总分</dt><dd>{totalScore}</dd>
        <dt>考试时长</dt><dd>{String(manifest.common_values.duration_minutes || '')} 分钟</dd>
        <dt>本次授权</dt><dd>{manifest.mode === 'parallel_ab' ? '冻结共享蓝图 + 逐卷初稿生成' : '逐卷初稿生成'}</dd>
        <dt>Token 上限</dt><dd>
          <input aria-label="批次Token预算上限" type="number" min="1000" max="50000000" step="10000"
            disabled={readOnly || Boolean(batchRun?.busy)} value={budgetTokens}
            onChange={e => setBudgetTokens(e.target.value)} />
        </dd>
      </dl>
      <table className="batch-table">
        <thead><tr><th>#</th><th>卷名</th><th>范围</th><th>单卷要求</th></tr></thead>
        <tbody>
          {manifest.rows.map((row, idx) => <tr key={row.row_id || idx}>
            <td>{idx + 1}</td>
            <td>{row.title}</td>
            <td>{row.scope_summary || '沿用公共教材范围'}</td>
            <td>{formatOverridesSummary(row.overrides)}</td>
          </tr>)}
        </tbody>
      </table>
      {batchRun?.error && <p role="alert" className="draft-error">{batchRun.error}</p>}
    </section>
    <footer className="six-footer">
      <button type="button" onClick={reopening ? () => setReopening(false) : onBack}>{reopening ? '← 返回当前批次' : '← 修改设置'}</button>
      <button type="button" className="six-primary" disabled={!canStart}
        onClick={async () => {
          if (!batchRun) return;
          const ok = await batchRun.start(manifest, parsedBudget, reopening);
          if (ok) setReopening(false);
        }}>
        {batchRun?.busy ? '正在发起…' : `生成 ${manifest.rows.length} 套试卷`}
      </button>
    </footer>
  </div>;
}
