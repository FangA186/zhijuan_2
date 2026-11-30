import { RequirementsActivity } from './RequirementsProgressIndicator';
import type { RequirementsInterpretation } from '../../types/requirements';

export function RequirementsReview({ result, current, busy, onReconcile, onResume, unavailable, onRefresh }: { result?: RequirementsInterpretation | null; current: boolean; busy?: boolean; unavailable?: boolean; onRefresh?: () => unknown; onReconcile?: () => unknown; onResume?: () => unknown }) {
  if (!result) return <p className="mt-3 text-sm text-zinc-600">先让 AI 理解原话，再核对包含范围、排除范围和命题要求。</p>;
  return <section aria-label="AI理解结果" className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 text-sm">
    <RequirementsActivity result={result} unavailable={unavailable} onRefresh={onRefresh} />
    {!current && <p className="mt-2 text-amber-900">填写内容已变化，需重新理解后确认。</p>}
    {result.error && <p role="alert" className="mt-2 text-amber-900">{result.error}</p>}
    {result.previous && <details className="mt-3"><summary>查看修改前的范围</summary><p>{result.previous.topics.join('、')}</p><p>排除：{result.previous.excluded_topics.join('、') || '无'}</p></details>}
    {result.summary && <p className="mt-2">{result.summary}</p>}
    {result.included.length > 0 && <details className="mt-3"><summary className="cursor-pointer font-medium">包含范围 · {result.included.length} 项</summary><p className="mt-2 leading-6">{result.included.join('、')}</p></details>}
    {result.excluded.length > 0 && <div className="mt-3"><h5 className="font-medium">排除范围</h5><p className="mt-1 leading-6">{result.excluded.join('、')}</p></div>}
    {result.requirements.length > 0 && <div className="mt-3"><h5 className="font-medium">必须核对的要求</h5><ul className="mt-1 list-disc space-y-1 pl-5">{result.requirements.map(r => <li key={r.id}>{r.text}{r.score_x100 !== null && `（${r.score_x100 / 100} 分）`}</li>)}</ul></div>}
    {result.adjustments.length > 0 && <div className="mt-3 text-amber-950"><h5 className="font-medium">确认后将应用的题槽调整</h5><ul className="mt-1 list-disc pl-5">{result.adjustments.map(r => <li key={r.question_id}>{r.question_id}：{r.kind || '保留题型'}{r.score_x100 !== null && ` · ${r.score_x100 / 100} 分`}；{r.reason}</li>)}</ul></div>}
    {result.questions.length > 0 && <div className="mt-3 text-amber-950"><h5 className="font-medium">请在上方要求中补充说明，再重新理解</h5><ul className="mt-1 list-disc pl-5">{result.questions.map(q => <li key={q}>{q}</li>)}</ul></div>}
    {result.status === 'RECONCILING' && onReconcile && <button type="button" disabled={busy} onClick={onReconcile} className="mt-3 rounded-lg border px-3 py-2">只读核对原运行</button>}
    {result.can_resume && current && onResume && <button type="button" disabled={busy} onClick={onResume} className="mt-3 rounded-lg border px-3 py-2">继续处理（可能调用AI）</button>}
    {result.status === 'RECONCILING' && <p className="mt-2">不会重新发送原调用，请先核对运行结果。</p>}
  </section>;
}
