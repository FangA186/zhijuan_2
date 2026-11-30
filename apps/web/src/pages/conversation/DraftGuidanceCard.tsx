import { difficultyDistribution, validateDifficultyFields } from './difficultyLevels';
import { ExamSettingsView } from './ExamSettingsView';
import { usePaperSetup } from './usePaperSetup';
import { PaperSetupOptions } from './PaperSetupOptions';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { useDraftPaper } from './useDraftPaper';
import { guidanceFacts, type GuidanceFields as Values } from './guidanceFacts';
import { GuidanceFields } from './GuidanceFields';
import { DraftRequirementsBrief } from './DraftRequirementsBrief';
import { DurationChoices } from './DurationChoices';
import { SelectedScopeTree } from './SelectedScopeTree';
import { BatchManifestSection } from './BatchManifestSection';
import { WorkbenchSelect } from '../../components/WorkbenchSelect';
import type { BatchManifestController } from './useBatchManifest';
import { usePaperListContext } from './PaperListContext';

export function DraftGuidanceCard({ snapshot, draft, onEditTextbook, onGenerated, brief, settingsOnly=false, onDirtyChange, batch }: {
  onDirtyChange?:(dirty:boolean)=>void; settingsOnly?: boolean; snapshot: WorkbenchSnapshot; draft: ReturnType<typeof useDraftPaper>;
  onEditTextbook: () => void; onGenerated: () => void; batch?: BatchManifestController;
  brief?: {sources:ReactNode;messages:ReactNode;composer:ReactNode;pending?:boolean};
}) {
  const setup = usePaperSetup(snapshot,draft.paper,!settingsOnly);
  const setupPanel = <PaperSetupOptions onEditReference={onEditTextbook} showStyles={!settingsOnly} setup={setup} snapshot={snapshot} draft={draft} disabled={draft.readOnly || draft.busy}/>;
  const bufferKey = 'workbench-brief:' + snapshot.session_id + ':' + (snapshot.draft_first?.content_revision || 0);
  const [buffer] = useState(() => {
    if (!(brief||settingsOnly) || typeof sessionStorage==='undefined') return {};
    return JSON.parse(sessionStorage.getItem(bufferKey) || '{}') as {fields?:Partial<Values>;policy?:string;requirements?:string;stylePreference?:string};
  });
  const [values, setValues] = useState<Values>(() => ({...guidanceFacts(snapshot.guidance, snapshot.material_understanding, draft.paper?.setup?.values, draft.paper?.spec, draft.paper?.setup?.region_label),...buffer.fields}));
  const [referencePolicy, saveReferencePolicy] = useState(buffer.policy || String(draft.paper?.setup?.values.reference_question_policy || snapshot.material_understanding?.values.reference_question_policy || (draft.paper?.spec?.content_outline as {reference_question_policy?:string}|undefined)?.reference_question_policy || (snapshot.material_understanding ? (settingsOnly ? 'strict' : '') : snapshot.mineru_outline&&!snapshot.structure?'layout_only':'strict')));
  const policyDirty = useRef(Boolean(buffer.policy));
  const setReferencePolicy = (value:string) => { policyDirty.current=true; saveReferencePolicy(value); };
  const savedPolicy = (draft.paper?.setup?.values.reference_question_policy as string|undefined) || (draft.paper?.spec?.content_outline as {reference_question_policy?:string}|undefined)?.reference_question_policy;
  useEffect(()=>{if(!policyDirty.current && savedPolicy && ['strict','layout_only','known_only','declared_slots'].includes(savedPolicy))saveReferencePolicy(savedPolicy);},[savedPolicy]);
  const [contentRequirements, setContentRequirements] = useState(buffer.requirements || String(draft.paper?.setup?.values.content_requirements || snapshot.material_understanding?.values.content_requirements || ''));
  const savedStylePref = String(draft.paper?.setup?.values.style_preference || draft.paper?.spec?.style_preference || draft.paper?.setup?.advice?.prompt || '');
  const [stylePreference, saveStylePreference] = useState(buffer.stylePreference ?? savedStylePref);
  const prefDirty = useRef(buffer.stylePreference !== undefined);
  const setStylePreference = (value: string) => { prefDirty.current = true; saveStylePreference(value); };
  useEffect(() => { if (!prefDirty.current) saveStylePreference(savedStylePref); }, [savedStylePref]);
  useEffect(()=>{if(!policyDirty.current&&snapshot.mineru_outline&&!snapshot.structure)saveReferencePolicy('layout_only');},[snapshot.mineru_outline,snapshot.structure]);
  const sourceQuestionsUncertain = !!snapshot.structure?.unresolved?.some(item => /missing_questions|questions|^q\d+/.test(item.field) && /缺失|未在|无定位|无法确定题型|无法确定作答/.test(item.reason));
  const dirty = useRef(new Set(Object.keys(buffer.fields || {}) as (keyof Values)[]));
  const previousSession = useRef(snapshot.session_id);
  const facts = JSON.stringify(guidanceFacts(snapshot.guidance, snapshot.material_understanding, draft.paper?.setup?.values, draft.paper?.spec, draft.paper?.setup?.region_label));
  useEffect(() => {
    const next = JSON.parse(facts) as Values;
    if (previousSession.current !== snapshot.session_id) {
      previousSession.current = snapshot.session_id;
      dirty.current.clear();
      policyDirty.current=false;
      prefDirty.current=false;
      saveReferencePolicy('strict');
      setContentRequirements('');
      saveStylePreference('');
      setValues(next);
    } else setValues(old => mergeDraftGuidanceValues(old, next, dirty.current));
  }, [facts, snapshot.session_id]);
  const durationFacts = snapshot.guidance?.duration_sources;
  useEffect(() => {
    if (!snapshot.material_understanding && durationFacts?.conflict && values.duration_sources_hash !== durationFacts.hash) {
      dirty.current.delete('duration_minutes');
      dirty.current.delete('duration_sources_hash');
      setValues(old => ({...old, duration_minutes: '', duration_sources_hash: ''}));
    }
  }, [durationFacts?.hash, values.duration_sources_hash, snapshot.material_understanding]);
  const update = (key: keyof Values, value: string) => {
    dirty.current.add(key);
    if (key === 'duration_minutes') {
      dirty.current.add('duration_sources_hash');
      setValues(old => ({...old, duration_minutes: value, duration_sources_hash: durationFacts?.hash || ''}));
    } else setValues(old => ({ ...old, [key]: value }));
  };
  useEffect(()=>{
    if (!(brief||settingsOnly)) return;
    const fields = Object.fromEntries([...dirty.current].map(k=>[k,values[k]]));
    sessionStorage.setItem(bufferKey,
      JSON.stringify({fields,policy:policyDirty.current ? referencePolicy : undefined,requirements:contentRequirements,stylePreference:prefDirty.current ? stylePreference : undefined}));
  },[bufferKey,values,referencePolicy,contentRequirements,stylePreference,Boolean(brief),settingsOnly]);
  useEffect(()=>{onDirtyChange?.(Boolean(batch?.dirty)||dirty.current.size>0||policyDirty.current||prefDirty.current||setup.dirty||(referencePolicy==='layout_only'&&contentRequirements!==String(draft.paper?.setup?.values.content_requirements||snapshot.material_understanding?.values.content_requirements||'')));},[values,referencePolicy,contentRequirements,stylePreference,setup.values,batch?.dirty,onDirtyChange]);
  const selection = snapshot.curriculum_selection;
  const paperList = usePaperListContext();
  const listTitle = paperList?.groups?.[0]?.title || batch?.rows?.[0]?.title || '';
  useEffect(() => {
    if (settingsOnly && !values.title.trim() && listTitle) setValues(old => old.title.trim() ? old : { ...old, title: listTitle });
  }, [settingsOnly, listTitle]);
  const hasBatchScope = Boolean(paperList?.totalPapers || (batch?.enabled && batch.rows.length > 0));
  const missing = [!(values.title.trim() || listTitle) && '标题', !values.region && '目标地区',
    !values.duration_minutes && '考试时长', !values.purpose && '用途', !values.difficulty_level && '难度', values.difficulty_level === 'custom' && !validateDifficultyFields(values).valid && '有效难度比例', snapshot.material_understanding && !referencePolicy && '参考卷用途'].filter(Boolean) as string[];
  const invalidDuration = Boolean(values.duration_minutes) && (!Number.isInteger(Number(values.duration_minutes)) || Number(values.duration_minutes) <= 0 || Number(values.duration_minutes) > 1440);
  if (!draft.enabled) return <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm">
    <h3 className="font-semibold">先初稿、后评分与点选编辑</h3>
    <p className="mt-2 leading-6">保留本页教材、章节、材料和原话；旧任务与旧审核记录不重发。启用后只需确认标题、地区、时长和用途。</p>
    <button type="button" disabled={draft.readOnly || draft.busy} onClick={() => void draft.enable()}
      className="mt-3 rounded-xl bg-emerald-800 px-4 py-2 text-white disabled:opacity-40">使用先初稿流程</button>
    {draft.error && <p role="alert" className="mt-2 text-red-700">{draft.error}</p>}
  </div>;
  const submit = async () => {
    if (!values.difficulty_level || (values.difficulty_level === 'custom' && !validateDifficultyFields(values).valid)) return;
    const primary = selection?.textbooks[0] || paperList?.groups?.[0]?.curriculum_selection?.textbooks?.[0];
    const fbSel = selection || paperList?.groups?.[0]?.curriculum_selection;
    const valuesToSend = { ...setup.values, title: (values.title.trim() || listTitle), region: values.region,
      duration_minutes: Number(values.duration_minutes), duration_sources_hash: values.duration_sources_hash, purpose: values.purpose,
      difficulty_level: values.difficulty_level, difficulty_distribution: difficultyDistribution(values),
      ...(values.total_score ? {target_total_score_x100: Math.round(Number(values.total_score)*100)} : {}),
      reference_question_policy: referencePolicy,
      ...(stylePreference.trim() ? {style_preference: stylePreference.trim()} : {}),
      ...(referencePolicy === 'layout_only' && contentRequirements.trim() ? {content_requirements: contentRequirements.trim()} : {}),
      ...(primary && fbSel ? { material_id: primary.material_id, curriculum_selection_hash: fbSel.selection_hash } :
        { material_id: snapshot.spec?.material_id, taught_scope: { topics: values.scope.trim().split('、').filter(Boolean) } }) };
    if (await (settingsOnly ? (batch?.enabled ? batch.save(valuesToSend) : draft.saveSetup(valuesToSend)) : draft.generate(valuesToSend))) { if (brief||settingsOnly) sessionStorage.removeItem(bufferKey); dirty.current.clear();policyDirty.current=false;prefDirty.current=false;onDirtyChange?.(false);onGenerated(); }
  };
  const batchBusy = draft.readOnly || draft.busy || Boolean(batch?.busy);
  const invalidBatchTotal = Boolean(batch?.enabled && values.total_score && (!Number.isFinite(Number(values.total_score)) || Number(values.total_score) <= 0));
  const liveCommon = { duration_minutes: Number(values.duration_minutes) || undefined, ...(values.total_score ? { target_total_score_x100: Math.round(Number(values.total_score) * 100) } : {}) };
  if (settingsOnly) return <ExamSettingsView snapshot={snapshot} values={values} update={update} policy={referencePolicy} onPolicy={setReferencePolicy}
    requirements={contentRequirements} onRequirements={setContentRequirements} stylePreference={stylePreference} onStylePreference={setStylePreference} deliveryMode={setup.delivery.mode} uncertain={sourceQuestionsUncertain} disabled={batchBusy}
    batchSection={batch && <BatchManifestSection batch={batch} snapshot={snapshot} baseTitle={values.title} commonTotalScore={values.total_score} onCommonTotalScore={v => update('total_score', v)} commonValues={liveCommon} disabled={batchBusy} />}
    blocked={[...setup.blocked,...missing,...(invalidDuration?['有效考试时长']:[]),...(invalidBatchTotal?['有效公共总分']:[]),...(batch?.enabled?batch.blocked:[]),...(!snapshot.material_understanding&&!snapshot.structure&&!snapshot.mineru_outline&&!hasBatchScope?['材料读取完成']:[]),
      ...(!selection&&!values.scope.trim()&&!hasBatchScope?['教材与范围']:[]),...(snapshot.mineru_outline&&referencePolicy!=='layout_only'?['沿用模板版式']:[]),
      ...(sourceQuestionsUncertain&&referencePolicy==='strict'?['原卷缺题处理']:[])]}
    error={draft.error || batch?.error || ''} setup={setupPanel} onSave={()=>void submit()} onBack={onEditTextbook}/>;
  if (brief) return <DraftRequirementsBrief snapshot={snapshot} values={values} update={update}
    policy={referencePolicy} onPolicy={setReferencePolicy} requirements={contentRequirements} onRequirements={setContentRequirements}
    uncertain={sourceQuestionsUncertain} disabled={draft.readOnly || draft.busy} busy={draft.busy} error={draft.error}
    setup={setupPanel} blocked={[...setup.blocked,...missing, ...(snapshot.execution_runtime?.ready===false ? [snapshot.execution_runtime.message || '生成服务尚未就绪'] : []), ...(invalidDuration ? ['有效考试时长'] : []), ...(!snapshot.material_understanding && !snapshot.structure && !snapshot.mineru_outline ? ['发送材料并完成解析'] : []),
      ...(snapshot.mineru_outline && referencePolicy !== 'layout_only' ? ['选择仅参考版式'] : []),
      ...(!selection && !values.scope.trim() ? ['教材与范围'] : []), ...(brief.pending ? ['先发送或清空待发送的文字和附件'] : []),
      ...(sourceQuestionsUncertain && referencePolicy === 'strict' ? ['参考卷题量处理方式'] : [])]}
    onGenerate={()=>void submit()} onTextbook={onEditTextbook} sources={brief.sources} messages={brief.messages} composer={brief.composer}/>;
  return <div className="text-sm">
    <h3 className="text-xl font-semibold">确认基本信息</h3>
    <p className="mt-2 text-zinc-600">本阶段不确认总分或逐题分值。评分证据保留在来源中，初稿生成后通过对话处理。</p>
    <div className="my-3">
      <label className="block font-medium" htmlFor="reference-content-mode">参考文件用途</label>
      <WorkbenchSelect id="reference-content-mode" ariaLabel="参考文件用途" value={referencePolicy === 'layout_only' ? 'layout_only' : 'questions'}
        disabled={draft.readOnly || draft.busy} className="mt-2"
        options={[{ value: 'questions', label: '已有试题的参考卷：参考题型和题量' }, { value: 'layout_only', label: '空白版式模板：只参考版式，按我的要求出题' }]}
        onChange={value => setReferencePolicy(value === 'layout_only' ? 'layout_only' : 'strict')} />
      {referencePolicy === 'layout_only' && <p className="mt-2 text-zinc-600">保留纸张、分栏和卷头；模板中的占位题号、示例题及原卷题量不限制新卷。新卷题量、题型和材料分组按你的命题要求生成。</p>}
      {referencePolicy === 'layout_only' && <label className="mt-3 block font-medium">新卷题量与分组要求（可补充）
        <textarea aria-label="新卷题量与分组要求" value={contentRequirements} maxLength={6000} rows={3}
          disabled={draft.readOnly || draft.busy} onChange={event => setContentRequirements(event.target.value)}
          className="mt-2 w-full rounded border bg-white p-2 font-normal" />
        <span className="mt-1 block text-xs font-normal text-zinc-600">保留此前全部要求；如题量有冲突，以这里本次确认的要求为准。</span>
      </label>}
    </div>
    {sourceQuestionsUncertain && referencePolicy !== 'layout_only' && <div className="my-3 rounded-xl border border-amber-300 bg-amber-50 p-3">
      <p>原卷存在缺题或题号跳跃。请确认新试卷的题量处理方式；未读完整的页面仍需先重新解析。</p>
      <WorkbenchSelect ariaLabel="参考卷题量处理" value={referencePolicy} disabled={draft.readOnly || draft.busy} className="mt-2"
        options={[{ value: 'strict', label: '请选择处理方式' }, { value: 'declared_slots', label: '按原卷标注题数补齐，并连续编号' }, { value: 'known_only', label: '仅保留原卷已确认题目及原题号' }]}
        onChange={setReferencePolicy} />
    </div>}
    <DurationChoices facts={durationFacts} value={values.duration_minutes}
      disabled={draft.readOnly || draft.busy} onSelect={value => update('duration_minutes', value)} />
    {setupPanel}
    <GuidanceFields values={values} update={update} hideScope={Boolean(selection)} disabled={draft.readOnly || draft.busy} draft />
    <details className="mt-3 rounded-xl bg-zinc-50 p-3">
      <summary className="cursor-pointer font-medium">教材、章节与命题要求摘要</summary>
      <div className="mt-2">
        {selection?.textbooks.map(book => <div key={book.material_id} className="mb-3">
          <p>{book.title} · {book.node_ids.length} 个已选目录项</p>
          <SelectedScopeTree nodes={book.selected_units} />
        </div>)}
        {!selection && <p>{values.scope || '范围待补充'}</p>}
        <p className="mt-2 text-zinc-600">教师原话和全部有效材料将一起进入初稿理解；评分疑问后置，不作为生成阻断。</p>
      </div>
    </details>
    <button type="button" onClick={onEditTextbook} className="mt-3 text-emerald-800 underline">返回第一步修改教材</button>
    {draft.paper?.spec.scoring_intent != null && <p className="mt-3 text-zinc-600">评分状态：初稿后处理，不在本步骤确认。</p>}
    <div className="mt-4 flex flex-wrap items-center gap-3 border-t pt-3">
      {(missing.length > 0 || invalidDuration) && <p role="status">{missing.length ? `请补全：${missing.join('、')}` : '考试时长须为正整数'}</p>}
      <button type="button" disabled={draft.readOnly || draft.busy || setup.blocked.length > 0 || (sourceQuestionsUncertain && referencePolicy === 'strict') || missing.length > 0 || invalidDuration || !selection && !values.scope.trim()}
        onClick={() => void submit()} className="ml-auto rounded-xl bg-zinc-900 px-4 py-2 text-white disabled:opacity-40">
        {draft.busy ? '正在提交…' : draft.paper?.content ? '生成新初稿（明确调用AI）' : '生成试卷初稿（明确调用AI）'}
      </button>
    </div>
    {draft.error && <p role="alert" className="mt-3 text-red-700">{draft.error}</p>}
  </div>;
}

export function mergeDraftGuidanceValues(current: Values, next: Values, dirty: Set<keyof Values>): Values {
  return Object.fromEntries(Object.entries(next).map(([key,value]) => [key, dirty.has(key as keyof Values) ? current[key as keyof Values] : value])) as unknown as Values;
}
