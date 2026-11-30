import { useRef, useState } from 'react';
import type { DraftLayoutState } from '../../types/draftPaper';

const labels = { PENDING: '等待复核', RUNNING: '正在逐页复核', REVIEW: '请核对版式问题',
  PASS: '逐页复核通过', PAUSED: '排版复核已暂停', BLOCKED: '排版复核未通过', UNKNOWN: '复核结果待核对' };

export function PrintLayoutReview({ job, disabled, advisory = false, wordOnly = false, onContinue, onRefresh }: {
  job: DraftLayoutState['job']; disabled: boolean; wordOnly?: boolean; advisory?: boolean;
  onContinue: () => unknown; onRefresh: () => unknown;
}) {
  const lock = useRef(false);
  const [pending, setPending] = useState(false);
  const review = job?.visual_review;
  if (!review || wordOnly) return null;
  const resume = async () => {
    if (lock.current || disabled) return;
    lock.current = true; setPending(true);
    try { await onContinue(); } finally { lock.current = false; setPending(false); }
  };
  return <div className="space-y-3 break-words text-sm" aria-label="排版复核状态">
    <p role="status"><strong>{advisory && review.status === 'REVIEW' ? 'AI 版式复核意见' : labels[review.status] || '复核状态待核对'}</strong>
      {review.applied_repair_rounds > 0 && <span> · 历史修复 {review.applied_repair_rounds} 轮</span>}</p>
    {review.issues.length > 0 && <ul className="max-h-40 list-disc space-y-1 overflow-auto pl-5">
      {review.issues.map((issue, index) => <li key={index}>第 {issue.page} 页：{issue.message}</li>)}
    </ul>}
    {!(advisory && review.status === 'REVIEW') && review.blocked_reason && <p>{review.blocked_reason}</p>}
    {review.status === 'UNKNOWN' && <p>本次实际用量待核对，不按零消耗处理。</p>}
    {review.status !== 'UNKNOWN' && review.usage?.total_tokens !== undefined &&
      <p>累计复核用量：{review.usage.total_tokens.toLocaleString()} tokens</p>}
    {review.status === 'PAUSED' && review.can_continue && job?.renderer_current && job?.input_current !== false && <>

      <button type="button" onClick={() => void resume()} disabled={disabled || pending || !review.candidate_sha256}
        className="min-h-11 w-full rounded-lg bg-zinc-900 px-4 py-2 text-white disabled:cursor-not-allowed disabled:opacity-50">
        {pending ? '正在提交确认…' : '运行版式复核（消耗 tokens）'}
      </button>
    </>}
    {['PAUSED', 'BLOCKED', 'UNKNOWN'].includes(review.status) &&
      <button type="button" onClick={() => void onRefresh()} className="min-h-11 underline underline-offset-4">刷新状态（不调用模型）</button>}
  </div>;
}
