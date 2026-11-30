import { useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { formatOverridesSummary } from './batchDraftHelpers';
import { BatchRowAdjustModal } from './BatchRowAdjustModal';
import type { BatchManifestController } from './useBatchManifest';
import './batchManifest.css';

export function BatchManifestSection({ batch, snapshot, commonTotalScore, onCommonTotalScore, commonValues, disabled }: {
  batch: BatchManifestController;
  snapshot: WorkbenchSnapshot;
  baseTitle?: string;
  commonTotalScore: string;
  onCommonTotalScore: (value: string) => void;
  commonValues: Record<string, unknown>;
  disabled: boolean;
}) {
  const [editingIndex, setEditingIndex] = useState<number | null>(null);
  if (!batch.enabled) {
    if (batch.prefill && !batch.prefillDismissed) {
      return <div className="batch-prefill-banner" role="region" aria-label="多卷建议">
        <span>识别到多卷出题意图（共 {batch.prefill.rows.length} 套）</span>
        <div className="batch-prefill-actions">
          <button type="button" disabled={disabled} onClick={batch.applyPrefill}>应用多卷清单</button>
          <button type="button" disabled={disabled} onClick={batch.dismissPrefill}>按单卷继续</button>
        </div>
      </div>;
    }
    return null;
  }

  const editingRow = editingIndex !== null ? batch.rows[editingIndex] : null;
  return <div className="batch-section" aria-label="多卷出卷清单">
    {batch.manifest?.stale && <p role="alert" className="draft-error">{batch.manifest.stale_reason || '材料已变化，请核对后重新保存。'}</p>}
    <div className="batch-toolbar">
      <span className="batch-muted">多卷出卷清单（地区、用途、难度默认整批共用，单行点「调整」可单独修改）</span>
      <label className="batch-common-score">公共总分（分）
        <input aria-label="公共总分" type="number" min="1" placeholder="选填" disabled={disabled}
          value={commonTotalScore} onChange={e => onCommonTotalScore(e.target.value)} />
      </label>
    </div>

    <table className="batch-table">
      <thead><tr><th className="batch-col-title">卷名</th><th className="batch-col-scope">范围</th><th className="batch-col-req">单卷要求</th><th className="batch-col-ops">操作</th></tr></thead>
      <tbody>
        {batch.rows.map((row, idx) => <tr key={row.row_id || `row-${idx}`}>
          <td className="batch-col-title">
            <strong>{row.title}</strong>
            {row.validation_issues.map((issue, j) => <div key={j} className="batch-row-issue" role="alert">
              <span>{issue.message}</span>
              {issue.candidates && issue.candidates.length > 0 && <div className="batch-candidates">
                {issue.candidates.map(c => <button key={c.node_id} type="button" disabled={disabled}
                  onClick={() => batch.updateRow(idx, { scope_node_ids: [c.node_id], scope_summary: c.path_label })}>{c.path_label}</button>)}
              </div>}
            </div>)}
          </td>
          <td className="batch-col-scope">
            {row.scope_summary ? <div className="batch-scope-list">
              {row.scope_summary.split('、').map((item, k) => <span key={k} className="batch-scope-line">{item}</span>)}
            </div> : '未指定范围'}
          </td>
          <td className="batch-col-req">{formatOverridesSummary(row.overrides)}</td>
          <td className="batch-col-ops"><div className="batch-row-actions">
            <button type="button" disabled={disabled} onClick={() => setEditingIndex(idx)}>调整</button>
            <button type="button" disabled={disabled || batch.rows.length <= (batch.mode === 'mixed_groups' ? 1 : 2)} onClick={() => batch.removeRow(idx)}>移除</button>
          </div></td>
        </tr>)}
      </tbody>
    </table>

    <div className="batch-footer-bar">
      <span className="batch-muted">共 {batch.rows.length} 套</span>
    </div>
    {batch.error && <p role="alert" className="draft-error">{batch.error}</p>}

    {editingRow && editingIndex !== null && <BatchRowAdjustModal mode={batch.mode} row={editingRow}
      commonValues={commonValues} selection={snapshot.curriculum_selection} disabled={disabled}
      onApply={patch => batch.updateRow(editingIndex, patch)} onClose={() => setEditingIndex(null)} />}
  </div>;
}
