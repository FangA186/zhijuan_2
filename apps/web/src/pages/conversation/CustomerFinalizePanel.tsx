import { DraftLayoutPanel } from './DraftLayoutPanel';
import { useState } from 'react';
import type { DraftPaper } from '../../types/draftPaper';
import type { useDraftPaper } from './useDraftPaper';
import { DraftArtifactPanel } from './DraftArtifactPanel';

export function CustomerFinalizePanel({ paper, draft, onLocate, stage = 'all' }: {
  paper: DraftPaper; draft: ReturnType<typeof useDraftPaper>; onLocate?: (id:string)=>void; stage?: 'all'|'review'|'finalize';
}) {
  const [reason, setReason] = useState('');
  const confirmed = paper.confirmations.find(item => item.status === 'CONFIRMED');
  const scoring = paper.scoring;
  const currentReviews = paper.reviews.filter(r => r.content_revision === paper.content?.revision && r.scoring_revision === (paper.scoring?.revision || 0));
  const issues = currentReviews.slice(0, 1).flatMap(review => (review.report?.issues || [])
    .map(issue => ({ review_id: review.review_id, issue })));
  const unresolved = issues.filter(item => item.issue.severity !== 'INFO');
  const canConfirmNormal = scoring && scoring.status !== 'STALE' && scoring.status !== 'NOT_APPLICABLE' && scoring.calculation?.maximum_x100 != null && !(scoring.calculation?.unknown_item_ids.length);
  const scoringSummary = scoring?.calculation ? scoring.calculation : null;
  const acceptAll = () => {
    const dispositions = unresolved.map(item => ({ review_id: item.review_id, issue_id: item.issue.issue_id,
      action: 'ACCEPTED', reason: reason.trim() || '客户已知悉并接受该建议' }));
    void draft.confirm(false, dispositions);
  };
  return <div className="space-y-4 text-sm">
    {draft.error && <p role="alert" className="text-red-700">{draft.error}</p>}
    {stage !== 'review' && <details><summary className="cursor-pointer font-medium">版式与打印设置</summary><div className="mt-3"><DraftLayoutPanel paper={paper} draft={draft} /></div></details>}
    <p className="font-medium">{stage === 'review' ? '检查试卷' : '确认当前版本并定稿'}</p>
    {stage !== 'finalize' && <button type="button" disabled={draft.readOnly || draft.busy || !paper.content}
      onClick={() => void draft.review()} className="rounded-lg border px-3 py-2 disabled:opacity-40">运行AI质量检查</button>}
    {scoringSummary && <div className="rounded-lg bg-zinc-50 p-3">
      <p>评分状态：{scoring ? {UNSPECIFIED:'未设置',PROPOSED:'待确认',CUSTOMER_CONFIRMED:'已确认',NOT_APPLICABLE:'不计分',STALE:'已过期'}[scoring.status] : '未设置'}（内容版本 {scoring?.content_revision}）</p>
      <p>计算满分：{scoring?.status === 'NOT_APPLICABLE' ? '不适用（无分值练习卷）' : scoringSummary.maximum_x100 == null ? '未定' : scoringSummary.maximum_x100 / 100 + '分'}
        {scoringSummary.bonus_x100 ? `（含附加 ${scoringSummary.bonus_x100 / 100} 分）` : ''}</p>
      {scoringSummary.target_difference_x100 ? <p className="text-amber-800">声明总分与计算合计差 {scoringSummary.target_difference_x100 / 100} 分</p> : null}
      {scoringSummary.unknown_item_ids.length ? <p className="text-amber-800">仍有未定评分项：{scoringSummary.unknown_item_ids.join('、')}</p> : null}
    </div>}
    {stage==='review' && !currentReviews.length && <p>{paper.reviews.length ? '题目或评分已更新，旧检查已失效。' : '当前版本尚无质量检查结果。'}</p>}
    {issues.filter(x => x.issue.severity === 'INFO').length > 0 && <details className="rounded-lg bg-sky-50 p-3"><summary>本轮检查提示（不阻断定稿）</summary><ul className="mt-2 space-y-2">{issues.filter(x => x.issue.severity === 'INFO').map(x => <li key={x.issue.issue_id}>{x.issue.message}</li>)}</ul></details>}
    {currentReviews.length > 1 && <details className="text-xs text-zinc-500"><summary>历史检查记录</summary>{currentReviews.slice(1).map(r => <p key={r.review_id}>{r.created_at} · {r.status} · 已由本轮检查更新，原记录保留</p>)}</details>}
    {unresolved.length > 0 && <div className="rounded-lg bg-amber-50 p-3">
      <p className="font-medium text-amber-900">AI建议（不代签，需客户处置）</p>
      <ul className="mt-2 space-y-2">
        {unresolved.map(item => <li key={item.review_id + item.issue.issue_id} className="text-xs">
          <p className="font-medium">{item.issue.message}</p>
          {onLocate && item.issue.node_ids.filter(id=>paper.content?.nodes.some(n=>n.node_id===id)).map(id=><button key={id} onClick={()=>onLocate(id)}>回到对应题目 · {id}</button>)}
          <p className="text-zinc-600">建议：{item.issue.suggestion}</p>
        </li>)}
      </ul>
      {stage !== 'review' && <><textarea value={reason} onChange={event => setReason(event.target.value)} rows={2}
        placeholder="记录接受原因（可选）" className="mt-2 w-full rounded-lg border p-2 text-sm" />
      <button type="button" disabled={draft.readOnly || draft.busy} onClick={acceptAll}
        className="mt-2 rounded-lg bg-amber-700 px-3 py-2 text-white disabled:opacity-40">已知悉并接受全部建议</button></>}
    </div>}
    {stage !== 'review' && !canConfirmNormal && <p role="status" className="text-amber-800">按分值定稿前，请在“分值”中应用完整且未过期的评分方案。无分值练习卷可使用下方独立入口。</p>}
    {stage !== 'review' && <div className="flex flex-wrap gap-2">
      <button type="button" disabled={draft.readOnly || draft.busy || !canConfirmNormal}
        onClick={() => void draft.confirm(false, [])} className="rounded-lg bg-emerald-700 px-3 py-2 text-white disabled:opacity-40">
        确认当前版本并定稿（按评分方案）
      </button>
      <button type="button" disabled={draft.readOnly || draft.busy}
        onClick={() => void draft.confirm(true, [])} className="rounded-lg border px-3 py-2 disabled:opacity-40">
        作为无分值练习卷定稿
      </button>
    </div>}
    {stage !== 'review' && confirmed && <div className="rounded-lg bg-emerald-50 p-3">
      <p>已确认版本：内容 {confirmed.content_revision}
        {confirmed.scoring_not_applicable ? '（无分值）' : ` · 评分 ${confirmed.scoring_revision}`}</p>
      <DraftArtifactPanel paper={paper} draft={draft} finalize />
    </div>}
  </div>;
}
