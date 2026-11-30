import { PrintLayoutReview } from './PrintLayoutReview';
import { CheckCircle2, LoaderCircle, WandSparkles } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { DraftPaper } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';
import { type FinalLayoutMode, type finalizeState } from './finalizeState';

export function FinalizeSteps({ paper, draft, mode, state, unscored, onUnscored, onScoring, onFiles }: {
  paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>; mode: FinalLayoutMode;
  state: ReturnType<typeof finalizeState>; unscored: boolean; onUnscored: (value: boolean) => void;
  onScoring: () => void; onFiles?: () => void;
}) {
  const [acceptIssues, setAcceptIssues] = useState(false);
  const [reason, setReason] = useState('');
  const [autoFinalize, setAutoFinalize] = useState(false);
  const finalizing = useRef(false);

  useEffect(() => {
    setAcceptIssues(false);
    setAutoFinalize(false);
  }, [paper.content?.revision, paper.scoring?.revision, paper.spec.revision, unscored, mode]);

  const unavailable = draft.readOnly || draft.busy;
  const rebuilding = mode === 'reference' && state.job?.rebuild_available && state.matches;
  const awaitingReview = mode === 'reference' && state.matches && state.job?.status === 'PAUSED'
    && state.currentInputs && state.job.visual_review?.status === 'PAUSED' && !!state.job.visual_review.can_continue;
  const findings = mode === 'reference' && state.currentInputs && state.job
    && (state.job.visual_review?.status === 'REVIEW' || state.prepared && state.job.visual_review?.status === 'BLOCKED');

  const scoreMissing = !unscored && !state.scoreReady;
  const incompleteContent = paper.content?.status !== 'EDITABLE_DRAFT';
  const issuesPending = state.issues.length > 0 && !acceptIssues;
  const actionBlocked = incompleteContent
    ? '当前试卷内容尚不完整，请返回初稿检查。'
    : scoreMissing
      ? '请先在编辑页「调整分值」中设置完整分值，或切换为无分值练习卷。'
      : issuesPending
        ? '请先阅读并处置本轮质量检查建议。'
        : '';

  const doConfirm = async () => {
    if (finalizing.current || unavailable || !state.prepared || actionBlocked) return;
    finalizing.current = true;
    try {
      const dispositions = acceptIssues ? state.issues.map(issue => ({
        review_id: state.review!.review_id, issue_id: issue.issue_id,
        action: 'ACCEPTED', reason: reason.trim() || '已阅读并接受本轮质量检查建议',
      })) : [];
      await draft.finalizeLayout(mode === 'reference' && !state.layoutApplied ? state.job!.job_id : null, unscored, dispositions);
    } finally {
      finalizing.current = false;
      setAutoFinalize(false);
    }
  };

  useEffect(() => {
    if (!autoFinalize || !state.prepared || state.confirmation || unavailable || actionBlocked || awaitingReview || findings) return;
    void doConfirm();
  }, [autoFinalize, state.prepared, state.confirmation, unavailable, actionBlocked, awaitingReview, findings]);

  const handleGenerate = () => {
    if (unavailable || actionBlocked || state.layoutRunning) return;
    if (state.prepared) {
      void doConfirm();
      return;
    }
    setAutoFinalize(true);
    if (mode === 'pdf') void draft.preparePdfLayout();
    else if (rebuilding) void draft.rebuildLayout(state.job!.job_id, unscored);
    else void draft.prepareLayout(unscored);
  };

  const busyNow = state.layoutRunning || (draft.busy && !state.confirmation);
  const buttonLabel = busyNow ? '正在生成试卷…' : state.prepared ? '确认并生成定稿文件' : '直接生成定稿试卷';

  return <aside className="final-workflow final-workflow-flat" aria-label="生成与定稿">
    <header>
      <h3>生成与定稿</h3>
      <p>{state.confirmation ? '已完成定稿，可直接下载文件。' : '沿用参考卷版式，一键生成可下载定稿文件。'}</p>
    </header>
    {draft.readOnly && <p className="final-notice" role="status">当前为只读角色，可查看和下载已有文件；由教师执行生成与定稿。</p>}
    {state.confirmation ? <div className="final-flat-body">
      <p className="final-confirmed"><CheckCircle2 size={17} />内容 v{state.confirmation.content_revision} · {state.confirmation.scoring_not_applicable ? '无分值练习卷' : `${(paper.scoring?.calculation?.maximum_x100 || 0) / 100} 分`}，已定稿。</p>
      {onFiles && <button type="button" className="final-primary" onClick={onFiles}>查看并下载定稿文件</button>}
    </div> : <div className="final-flat-body">
      <fieldset className="final-score-mode" disabled={unavailable || busyNow} aria-label="分值方式">
        <label><input type="radio" name="final-score-mode" checked={!unscored} onChange={() => onUnscored(false)} />按评分方案{state.scoreReady ? ` · ${paper.scoring!.calculation!.maximum_x100! / 100}分` : ''}</label>
        <label><input type="radio" name="final-score-mode" checked={unscored} onChange={() => onUnscored(true)} />无分值练习卷</label>
      </fieldset>
      {state.issues.length > 0 && <div className="final-review-issues"><strong>有 {state.issues.length} 项质量建议需要处置</strong>
        <ul>{state.issues.map(issue => <li key={issue.issue_id}><p>{issue.message}</p><p>建议：{issue.suggestion}</p></li>)}</ul>
        <label><input type="checkbox" checked={acceptIssues} disabled={unavailable} onChange={e => setAcceptIssues(e.target.checked)} />我已阅读并接受上述建议</label>
        <input aria-label="接受质量建议的原因" placeholder="接受原因（可选）" value={reason} disabled={unavailable} onChange={e => setReason(e.target.value)} />
      </div>}
      {(awaitingReview || findings) && <PrintLayoutReview advisory={!!state.prepared} job={state.job ?? null} disabled={unavailable}
        onContinue={draft.continueLayoutReview} onRefresh={draft.refresh} />}
      {!awaitingReview && <button type="button" className="final-primary" disabled={unavailable || busyNow || !!actionBlocked}
        onClick={handleGenerate}>
        {busyNow ? <LoaderCircle size={17} className="final-spin" /> : <WandSparkles size={17} />}
        {buttonLabel}
      </button>}
      {actionBlocked && <p className="final-helper">{actionBlocked}</p>}
      {!actionBlocked && state.layoutReason && !state.layoutRunning && <p className="final-warning">{state.layoutReason}</p>}
      {scoreMissing && <button type="button" className="final-text-button" onClick={onScoring}>返回编辑调整分值</button>}
    </div>}
    {/* <footer>修改题目、分值或版式后，需重新生成。</footer> */}
  </aside>;
}
