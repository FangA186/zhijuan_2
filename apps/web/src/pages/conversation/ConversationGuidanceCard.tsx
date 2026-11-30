// @refresh reset
import { useEffect, useRef, useState } from 'react';
import type { TextbookSummary } from '../../types/spec';
import type { WorkbenchGuidance } from '../../types/conversation';
import { blockerLabel, toLabel, translateReason } from './guidanceLabels';
import { guidanceFacts, type GuidanceFields as Values } from './guidanceFacts';
import { guidanceRequirementsChanged } from './guidancePlanReuse';
import { GuidanceFields } from './GuidanceFields';
import { useTextbookSelection } from './useTextbookSelection';
import { interpretedFields, sameRequirements } from './requirementsForm';
import { RequirementsReview } from './RequirementsReview';
import type { RequirementsInterpretation } from '../../types/requirements';
import { SelectedScopeTree } from './SelectedScopeTree';
import { InlineTextbookSelector } from './InlineTextbookSelector';

interface Props {
  structuredCurriculum?: boolean;
  curriculumSelection?: import('../../types/curriculumSelection').CurriculumSelection | null;
  selectedTextbook?: TextbookSummary | null;
  onEditTextbook?: () => void;
  guidance: WorkbenchGuidance;
  interpretation?: RequirementsInterpretation | null;
  onInterpret?: (values: Record<string, unknown>) => unknown;
  onConfirmInterpretation?: (values: Record<string, unknown>, ack: boolean) => unknown;
  busy?: boolean;
  progressUnavailable?: boolean;
  onRefreshProgress?: () => unknown;
  reusePlanReady?: boolean;
  generationStarted?: boolean;
  onSubmit: (values: Record<string, unknown>, confirm?: boolean, ackSource?: boolean) => void;
  onOpenActions?: () => void;
  onReconcile?: () => unknown;
  onResume?: () => unknown;
}
export function ConversationGuidanceCard({ structuredCurriculum, curriculumSelection, selectedTextbook, onEditTextbook, guidance, busy, progressUnavailable, onRefreshProgress, interpretation, onInterpret, onConfirmInterpretation, onReconcile, onResume, reusePlanReady = false, generationStarted = false, onOpenActions }: Props) {
  const [values, setValues] = useState(() => interpretedFields(interpretation, guidanceFacts(guidance)));
  const [dirty, setDirty] = useState<Set<keyof Values>>(() => new Set());
  const autoAck = guidance.source_completeness?.complete === true;
  const [ackSource, setAckSource] = useState(autoAck);
  useEffect(() => { if (autoAck) setAckSource(true); }, [autoAck]);
  const [editingRequirements, setEditingRequirements] = useState(false);
  const signature = JSON.stringify(interpretedFields(interpretation, guidanceFacts(guidance)));
  useEffect(() => {
    const next = JSON.parse(signature) as Values;
    setValues(old => Object.fromEntries(Object.entries(next).map(([key, value]) => [key, dirty.has(key as keyof Values) ? old[key as keyof Values] : value])) as Values);
  }, [signature, dirty]);
  useEffect(() => { setEditingRequirements(false); }, [signature]);
  const update = (key: keyof Values, value: string) => {
    setDirty(old => new Set(old).add(key));
    setValues(old => ({ ...old, [key]: value }));
  };
  const ready = (guidance.stage === 'ready_for_input' || (guidance.stage === 'blocked' && Boolean(guidance.template_summary)) || Boolean(interpretation) || reusePlanReady) && (!reusePlanReady || editingRequirements);
  const hint = guidance.requirements_hint;
  const lastAIScope = useRef('');
  useEffect(() => {
    if (!dirty.has('scope')) setValues(old => ({ ...old, scope: hint?.scope || (old.scope === lastAIScope.current ? '' : old.scope) }));
    lastAIScope.current = hint?.scope || '';
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hint?.scope, signature]);
  const textbooks = useTextbookSelection(update, interpretation?.material, selectedTextbook);
  const changed = guidanceRequirementsChanged(values, guidance, textbooks.chosen?.id, Boolean(curriculumSelection));
  const invalidNumber = !Number.isInteger(Number(values.duration_minutes)) || Number(values.duration_minutes) <= 0 || !Number.isFinite(Number(values.total_score)) || Number(values.total_score) <= 0 || Math.abs(Number(values.total_score) * 100 - Math.round(Number(values.total_score) * 100)) > 1e-7;
  const blockingLabels = [
    !values.region && '目标地区', !values.purpose && '考试用途',
    !curriculumSelection && !values.scope.trim() && '考查范围', !values.duration_minutes && '考试时长', !values.total_score && '总分',
  ].filter(Boolean) as string[];
  if (!textbooks.loading && !textbooks.chosen) blockingLabels.unshift('教材');
  const disabled = (reusePlanReady && (!editingRequirements || !changed)) || busy || textbooks.loading
    || !ready || blockingLabels.length > 0 || invalidNumber || !textbooks.chosen;
  const scopeSummary = curriculumSelection?.textbooks.map(book=>`${book.title}（${book.node_ids.length}个已选目录项）`).join('；');
  const summary = guidance.template_summary;
  const known = guidance.known_values || {};
  const show = (value: unknown) => value == null || value === '' ? '未提供／待确认' : String(value);
  const buildValues = () => {
    if (!textbooks.chosen) return null;
    const { scope, total_score, ...fields } = values;
    // Subject, grade and term come from the textbook the teacher picked, not from
    // title/file inference.
    const dims = textbooks.chosen.dims || {};
    return { ...fields, textbook: textbooks.chosen.title,
      subject_label: dims.zxxxk?.name || values.subject_label,
      grade_label: dims.zxxnj?.name || values.grade_label,
      module: dims.zxxcc?.name || values.module,
      material_id: textbooks.chosen.id, duration_minutes: Number(values.duration_minutes), total_score_x100: Math.round(Number(total_score) * 100),
      ...(curriculumSelection ? {curriculum_selection_hash:curriculumSelection.selection_hash} : {}),
      taught_scope: { topics: [curriculumSelection ? '以第一阶段明确勾选的各教材目录为本次范围。' : scope.trim()], scope_confirmed: false } };
  };
  const submittedValues = buildValues();
  const currentInterpretation = Boolean(interpretation && sameRequirements(submittedValues, interpretation.values));
  const interpreting = Boolean(interpretation && ['QUEUED', 'RUNNING', 'RECONCILING'].includes(interpretation.status));
  const canConfirm = currentInterpretation && interpretation?.status === 'COMPLETED' && !interpretation.questions.length;
  const alreadyConfirmed = currentInterpretation && interpretation?.status === 'CONFIRMED';
  const submit = () => {
    if (disabled || interpreting || alreadyConfirmed || !submittedValues) return;
    if (canConfirm) onConfirmInterpretation?.(submittedValues, ackSource);
    else onInterpret?.(submittedValues);
  };
  if (reusePlanReady && !editingRequirements) {
    const confirmed = guidanceFacts(guidance);
    return <div aria-label="已确认要求与原蓝图" className="my-3 rounded-xl border border-sky-200 bg-sky-50 p-4 text-xs leading-6">
      <h3 className="font-semibold">已确认要求与原蓝图保留</h3>
      <p>{confirmed.title} · {show(known.subject_label)} · {show(known.grade_label)} · {show(known.module)}</p>
      <p>考查范围：{scopeSummary || confirmed.scope}；总分：{confirmed.total_score}；时长：{confirmed.duration_minutes} 分钟</p>
      <p>{generationStarted ? '本次出卷沿用已确认要求与原蓝图；无需再次确认或规划。只有修改要求时才需要重新规划。' : '要求未变时，请使用上方“复用原蓝图，按原版式继续生成”；此处不再重新提交确认或规划。'}</p>
      {changed && <p>本地仍有未提交更改。可明确进入修改流程，或保留原要求继续。</p>}
      <button type="button" disabled={busy} onClick={() => setEditingRequirements(true)}
        className="mt-2 rounded border border-zinc-400 bg-white px-3 py-2 disabled:opacity-40">修改要求并重新规划</button>
    </div>;
  }
  if (!interpretation && !summary && ['blocked', 'parsing'].includes(guidance.stage)) return <div
    role={guidance.stage === 'blocked' ? 'alert' : 'status'} className="my-3 rounded-xl border p-4 text-xs">
    <p className="font-medium">{guidance.status_label}</p>
    <p className="mt-2">原卷已接收；结构提取完成后再确认出卷要求。</p>
    {guidance.blocking_reasons.map((reason, i) => <p className="mt-2" key={i}>{translateReason(blockerLabel(reason))}</p>)}
  </div>;
  if (!interpretation && !editingRequirements && (guidance.stage === 'in_progress' || guidance.stage === 'completed')) return <div className="my-3 rounded-xl border p-4 text-xs">
    <p>{guidance.status_label}：{show(known.subject_label)} · {show(known.grade_label)} · {show(known.module)}</p>
    <p>考查范围：{scopeSummary || show(values.scope)}；总分：{show(values.total_score)}；时长：{show(values.duration_minutes)}</p>
  </div>;
  return <div className="text-sm">
    <h3 className="text-xl font-semibold">{reusePlanReady ? '明确修改要求并重新规划' : '完善这份试卷的要求'}</h3>
    {reusePlanReady && <p className="mt-2 text-amber-800">只有修改了要求才可提交。保存后会更新规格并重新规划，可能产生新的模型费用；原蓝图不会作为本次继续入口。</p>}
    {!curriculumSelection && hint && <div className="mt-2 rounded-lg bg-sky-50 px-3 py-2 text-[11px] leading-5 text-sky-900">
      <p>{hint.scope ? 'AI已根据原话与材料提出范围建议，请核对后确认。' : 'AI范围整理状态'}</p>
      {hint.message && <p role="status">{hint.message}</p>}
      {hint.questions?.map(question => <p key={question} className="mt-1 text-amber-800">待核对：{question}</p>)}
      {(hint.requirements?.length ?? 0) > 0 && <ul className="mt-1 list-disc pl-4">
        {hint.requirements!.slice(0, 6).map(item => <li key={item}>{item}</li>)}
      </ul>}
      {hint.scope && <p className="mt-1">确认后才会将范围和要求用于命题；当前是待核对建议。</p>}
    </div>}
    <details className="mt-3 rounded-xl bg-zinc-50 p-3"><summary className="cursor-pointer font-medium">查看参考卷解析详情</summary><div className="mt-2 flex flex-wrap gap-3">
      <span>原卷标题：{show(summary?.title)}</span>
      <span>参考卷结构：{show(summary?.question_count)} 小问</span>
      <span>原卷总分：{show(summary?.total_score_x100 == null ? null : summary.total_score_x100 / 100)}</span>
      <span>原卷时长：{show(summary?.duration_minutes)}</span>
      <span>原卷地区：{show(summary?.source_region)}（不自动作为目标地区）</span>
      <span>纸张：{show(known.paper_size)}；栏数：{show(known.columns)}；字号：{show(known.font_size_pt)}</span>
      <span>已识别题型：{summary?.question_types?.length ? summary.question_types.map(toLabel).join('、') : '未提供／待确认'}</span>
    </div>
    </details>
    {guidance.blocking_reasons.length > 0 && <div role="alert" className="mt-3 rounded-xl bg-amber-50 p-3 text-amber-950">
      <p>参考卷有 {guidance.blocking_reasons.length} 项提示，请在确认前核对。</p>
      <details className="mt-2"><summary className="cursor-pointer font-medium">查看需要核对的内容</summary>
        <ul className="mt-2 list-disc pl-4">{guidance.blocking_reasons.map((reason, i) => <li key={i}>{translateReason(blockerLabel(reason))}</li>)}</ul>
      </details>
    </div>}
    <GuidanceFields values={values} update={update} hideScope={Boolean(curriculumSelection) || structuredCurriculum} />
    {onEditTextbook ? <div aria-label="教材确认摘要" className="mt-3 rounded-lg bg-zinc-50 p-3">
      {curriculumSelection ? <><p>已选 {curriculumSelection.textbooks.length} 本教材，范围来自第一步勾选：</p><ul className="mt-2 list-disc pl-4">{curriculumSelection.textbooks.map(book=><li key={book.material_id}>{book.title} · {book.node_ids.length} 个目录项<details className="my-1"><summary className="cursor-pointer text-emerald-800">查看勾选章节</summary><SelectedScopeTree nodes={book.selected_units}/></details></li>)}</ul></> : <p>{textbooks.chosen ? `已选教材：${textbooks.chosen.title}` : '请先在第一步选择教材。'}</p>}
      <button type="button" disabled={busy} onClick={onEditTextbook} className="mt-2 text-emerald-800 underline">返回第一步修改教材</button>
    </div> : ready ? <InlineTextbookSelector items={textbooks.items} chosen={textbooks.chosen} loading={textbooks.loading}
      error={textbooks.error} busy={busy} query={textbooks.query} onQuery={textbooks.setQuery}
      onSearch={() => void textbooks.lookup(textbooks.query)}
      onChoose={textbooks.choose} onRetry={() => void textbooks.lookup(textbooks.query)} />
      : <p className="mt-3 text-zinc-600">已确认教材：{show(values.textbook)}</p>}
    <p className="mt-3 text-zinc-500">已确认要求优先于原卷事实；更改学科或年级后，请一并核对教材、册次及范围。</p>
    {autoAck
      ? <p className="mt-3 text-zinc-600">系统已核对：参考卷 {guidance.source_completeness?.pages ?? 0} 页完整，无需手动勾选。</p>
      : <label className="mt-3 flex items-center gap-2"><input type="checkbox" checked={ackSource} onChange={e => setAckSource(e.target.checked)} />已核对参考卷页数完整</label>}
    {onOpenActions && <button type="button" disabled={busy} onClick={onOpenActions}
      className="mt-2 text-zinc-500 underline-offset-2 hover:underline">附件或用途需要修改？打开材料编辑</button>}
    <RequirementsReview unavailable={progressUnavailable} onRefresh={onRefreshProgress} result={interpretation} current={currentInterpretation} busy={busy} onReconcile={onReconcile} onResume={onResume} />
    <div className="mt-4 flex flex-wrap items-center gap-3 border-t pt-3">
      {disabled && <p role="status">{busy ? '正在调度…' : reusePlanReady && !changed
        ? '要求没有实际变更，请使用上方复用原蓝图入口。' : !ready ? guidance.status_label
        : invalidNumber ? '考试时长和总分须为正数。'
        : blockingLabels.length ? `请补全：${blockingLabels.join('、')}` : '请核对以上要求后提交。'}</p>}
      <button type="button" disabled={disabled || interpreting || alreadyConfirmed || !onInterpret || !onConfirmInterpretation} onClick={submit} className="ml-auto rounded-xl bg-zinc-900 px-4 py-2 text-white disabled:opacity-50">{busy ? '正在提交…' : interpreting ? (interpretation?.status === 'RECONCILING' ? '等待核对结果' : '处理中…') : alreadyConfirmed ? '要求已确认' : canConfirm ? '确认这些要求并继续' : '理解并整理要求（调用AI）'}</button>
      {reusePlanReady && <button type="button" disabled={busy} onClick={() => {
        setValues(guidanceFacts(guidance)); setDirty(new Set()); setEditingRequirements(false);
      }} className="rounded border px-3 py-2">放弃未保存更改，保留原蓝图</button>}
    </div>
  </div>;
}
