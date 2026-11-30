import type { BatchRun } from '../../types/batchRun';
import { BatchReviewDeliveryPanel } from './BatchReviewDeliveryPanel';

const STATUS_LABELS: Record<string, string> = {
  PENDING: '排队中', QUEUED: '已入队', BLUEPRINTING: '蓝图生成中', RUNNING: '生成中',
  RECONCILING: '核对中', COMPLETED: '已出稿', PARTIAL_FAILED: '部分完成',
  FAILED: '失败', PAUSED_BUDGET: '预算暂停', CANCELLED: '已取消',
};

export function BatchRunPanel({ run, busy, readOnly, error, onBack, onOpenSession, onCancelRemaining, onRetryItem, onReopen }: {
  run: BatchRun;
  busy: boolean;
  readOnly: boolean;
  error: string;
  onBack: () => void;
  onOpenSession: (sessionId: string) => void;
  onCancelRemaining: () => void;
  onRetryItem: (itemId: string) => void;
  onReopen: () => void;
}) {
  const modeLabel = run.mode === 'parallel_ab' ? 'A/B 平行卷' : run.mode === 'mixed_groups' ? '多组混合出卷' : '分单元出卷';
  const terminal = ['COMPLETED', 'PARTIAL_FAILED', 'FAILED', 'CANCELLED'].includes(run.status);

  return <div className="six-stage">
    <header className="six-heading"><h2>多卷出题进度</h2></header>
    <section className="six-exam-summary">
      <div className="batch-run-head">
        <h3>{run.title} · {modeLabel}</h3>
        <span className="batch-status-pill" data-status={run.status}>{STATUS_LABELS[run.status] || run.status}</span>
      </div>
      <dl>
        <dt>出稿进度</dt><dd>已出稿 {run.counts.drafted} / {run.counts.total} 套 · 已定稿 {run.counts.finalized} 套</dd>
        <dt>Token 预算</dt><dd>已结算 {run.budget.settled_tokens.toLocaleString()} · 在途预留 {run.budget.reserved_tokens.toLocaleString()} / 上限 {run.budget.limit_tokens.toLocaleString()}</dd>
        {run.mode === 'parallel_ab' && <><dt>共享蓝图</dt><dd>{STATUS_LABELS[run.blueprint.status] || run.blueprint.status}{run.blueprint.error ? `（${run.blueprint.error}）` : ''}</dd></>}
      </dl>

      <table className="batch-table">
        <thead><tr><th>#</th><th>卷名</th><th>范围</th><th>状态</th><th>操作</th></tr></thead>
        <tbody>
          {run.items.map((item, idx) => <tr key={item.item_id}>
            <td>{idx + 1}</td>
            <td>
              <strong>{item.title}</strong>
              {item.last_error && <div className="batch-row-issue" role="alert">{item.last_error}</div>}
            </td>
            <td>{item.scope_summary || '沿用公共范围'}</td>
            <td>{STATUS_LABELS[item.status] || item.status}</td>
            <td className="batch-row-actions">
              {item.has_content && <button type="button" onClick={() => onOpenSession(item.child_session_id)}>编辑初稿</button>}
              {!item.has_content && item.status !== 'RECONCILING' && <button type="button" onClick={() => onOpenSession(item.child_session_id)}>打开卷</button>}
              {item.actions.includes('retry') && <button type="button" disabled={readOnly || busy} onClick={() => onRetryItem(item.item_id)}>重试此卷</button>}
              {item.status === 'RECONCILING' && <span className="batch-muted">核对中</span>}
            </td>
          </tr>)}
        </tbody>
      </table>
      {error && <p role="alert" className="draft-error">{error}</p>}
    </section>

    <BatchReviewDeliveryPanel run={run} readOnly={readOnly} onOpenSession={onOpenSession} />

    <footer className="six-footer">
      <button type="button" onClick={onBack}>← 返回考试设置</button>
      <div className="batch-run-actions">
        {run.can_cancel_remaining && <button type="button" disabled={readOnly || busy} onClick={onCancelRemaining}>取消剩余任务</button>}
        {terminal && <button type="button" className="six-primary" disabled={readOnly || busy} onClick={onReopen}>再开一批</button>}
      </div>
    </footer>
  </div>;
}
