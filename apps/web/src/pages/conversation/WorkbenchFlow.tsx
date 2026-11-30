import { DraftSixStepFlow } from './DraftSixStepFlow';
// @refresh reset
import { useEffect, useRef, useState } from 'react';
import type { WorkbenchSnapshot } from '../../types/conversation';
import type { useConversation } from './useConversation';
import { ConversationComposer } from './ConversationComposer';
import { SubmissionFeedback } from './SubmissionFeedback';
import { ConversationFileCapsule } from './ConversationFileCapsule';
import { ConversationGuidanceCard } from './ConversationGuidanceCard';
import { ConversationMessages } from './ConversationMessages';
import { ConversationLivePaper } from './ConversationLivePaper';
import { WorkbenchRailActions } from './WorkbenchRailActions';
import { WorkbenchRailDebug } from './WorkbenchRailDebug';
import { WorkbenchRailFiles } from './WorkbenchRailFiles';
import { PlanningRepairStatus } from './PlanningRepairStatus';
import { useFirstStepTextbook } from './useFirstStepTextbook';
import { MultiTextbookSelector } from './MultiTextbookSelector';
import { WorkbenchProgress } from './WorkbenchProgress';
import { useDraftPaper } from './useDraftPaper';
import { DraftRequirementsStage } from './DraftRequirementsStage';
import { DraftGuidanceCard } from './DraftGuidanceCard';
import { DraftPaperStage } from './DraftPaperStage';
import { DraftFlowUtilities } from './DraftFlowUtilities';
import { DraftStepNavigation } from './DraftStepNavigation';
import { DraftScoringStage } from './DraftScoringStage';
import { FinalizeWorkspace } from './FinalizeWorkspace';
import type { LayoutActions, RailPanel } from './WorkbenchRail';

function currentStep(snapshot: WorkbenchSnapshot | null) {
  if (!snapshot) return 0;
  if (snapshot.workflow_mode === 'draft_first_v1') {
    if (snapshot.draft_first?.confirmation_id) return 3;
    if ((snapshot.draft_first?.content_revision || 0) > 0 || snapshot.task?.stage === 'draft_generation') return 2;
    if (!snapshot.guidance || (['template_parse', 'workbench_message'].includes(snapshot.task?.kind || '')
      && ['QUEUED', 'RUNNING', 'RECONCILING', 'FAILED', 'CANCELLED'].includes(snapshot.task?.status || ''))) return 0;
    return 1;
  }
  if (snapshot.task?.stage === 'requirements') return 1;
  if (['template_parse', 'workbench_message'].includes(snapshot.task?.kind || '') && ['QUEUED', 'RUNNING', 'PAUSED', 'FAILED', 'PARTIAL_FAILED', 'RECONCILING', 'CANCELLED'].includes(snapshot.task?.status || '')) return 0;
  if (['FAILED', 'PARTIAL_FAILED', 'RECONCILING', 'CANCELLED'].includes(snapshot.task?.status || '')) return 2;
  if (snapshot.workflow?.stage === 'completed') return 3;
  if (['planning', 'generating', 'rendering', 'failed', 'blocked'].includes(snapshot.workflow?.stage || '') || snapshot.guidance?.stage === 'in_progress') return 2;
  if (snapshot.guidance?.stage === 'ready_for_input') return 1;
  return 0;
}

export function WorkbenchFlow({ state, layout, onExport }: {
  state: ReturnType<typeof useConversation>; layout: LayoutActions;
  onExport: (type: 'student_pdf' | 'teacher_pdf' | 'json') => void;
}) {
  const { snapshot, busy } = state;
  const draft = useDraftPaper(snapshot, state.role, () => state.load());
  const actual = currentStep(snapshot);
  const selection = snapshot?.curriculum_selection;
  const legacyDraft = useFirstStepTextbook(snapshot?.session_id, snapshot?.requirements_interpretation?.material);
  const legacyMaterial = snapshot?.curriculum_selection_initialized ? null : legacyDraft.chosen;
  const primary = selection?.textbooks[0];
  const selectedTextbook = primary ? {id:primary.material_id,title:primary.title,dims:primary.dims} : legacyMaterial;
  const [selected, setSelected] = useState(actual);
  const [details, setDetails] = useState<RailPanel | null>(null);
  const [moreOpen, setMoreOpen] = useState(false);
  const viewport = useRef<HTMLDivElement>(null);
  const feedback = useRef<HTMLDivElement>(null);
  const wasSending = useRef(false);
  const previous = useRef({ session: snapshot?.session_id, actual });
  useEffect(() => {
    if (previous.current.session !== snapshot?.session_id) {
      const stored = sessionStorage.getItem('workbench-step:' + snapshot?.session_id);
      const step = stored === null ? actual : Number(stored);
      setSelected(snapshot?.workflow_mode === 'draft_first_v1' && [0,1,2,3,4].includes(step)
        && (step < 2 || actual >= 2) ? step : actual);
    } else if (previous.current.actual !== actual) setSelected(actual);
    previous.current = { session: snapshot?.session_id, actual };
  }, [snapshot?.session_id, actual]);
  useEffect(() => { viewport.current?.scrollTo({ top: 0 }); }, [selected]);
  useEffect(() => {
    if (state.sending || wasSending.current) feedback.current?.scrollIntoView({ block: 'nearest' });
    wasSending.current = state.sending;
  }, [state.sending]);
  const openPanel = (panel: RailPanel | null) => {
    if (panel === 'requirements') navigate(1);
    else if (panel === 'files') navigate(3);
    else { setDetails(panel); setMoreOpen(Boolean(panel)); }
  };
  const draftMode = snapshot?.workflow_mode === 'draft_first_v1';
  const topUtilities = draftMode;
  const navigate = (index:number) => {
    if (draftMode && snapshot) sessionStorage.setItem('workbench-step:' + snapshot.session_id, String(index));
    setSelected(index);
  };
  const selectStep = (index: number) => { if (index === 4) draft.setSelected([]); navigate(index); };
  if (draftMode && snapshot) return <DraftSixStepFlow state={state} draft={draft} onExport={onExport}/>;
  return <main className="flex min-h-0 flex-1 flex-col bg-[#f7f9f8]">
    {draftMode ? <div className="draft-progress-row"><DraftStepNavigation selected={selected} actual={actual} hasContent={Boolean(draft.paper?.content)} onSelect={selectStep} />
      {topUtilities && <DraftFlowUtilities open={moreOpen} active={details === 'actions' ? 'actions' : details === 'debug' ? 'debug' : 'records'}
        onOpen={() => { setDetails(null); setMoreOpen(true); }} onClose={() => setMoreOpen(false)}
        onTab={tab => setDetails(tab === 'actions' ? 'actions' : null)}
        records={<ConversationMessages snapshot={snapshot} busy={busy} state={state} onOpenPanel={openPanel} onExport={onExport} onOpenSession={id => state.select(id)} />}
        actions={<WorkbenchRailActions snapshot={snapshot} busy={busy} state={state} />}
        debug={<WorkbenchRailDebug snapshot={snapshot} />} />}
    </div> : <WorkbenchProgress snapshot={snapshot} busy={busy} state={state} actual={actual} selected={selected} onSelect={setSelected} onOpenPanel={openPanel} />}

    <div ref={viewport} className={draftMode && [0,1,2].includes(selected) ? 'min-h-0 flex-1 overflow-y-auto' : 'min-h-0 flex-1 overflow-y-auto px-4 py-6 sm:px-8'}>
      <div className={`mx-auto ${selected === 2 || draftMode && (selected < 2 || selected === 3) ? 'max-w-none' : 'max-w-5xl'}`}>
        {draftMode && <section hidden={selected > 1} aria-label="教材与要求"><DraftRequirementsStage key={snapshot.session_id + ':' + (snapshot.draft_first?.content_revision || 0)} state={state} draft={draft} onGenerated={()=>navigate(2)} onExport={onExport}/></section>}
        {!draftMode && <>
        <section hidden={selected !== 0} aria-label="教材与材料" className="rounded-2xl bg-white p-4 sm:p-7">
          <h2 className="text-xl font-semibold">教材与材料</h2><p className="mt-2 text-sm text-zinc-600">选择教材，添加参考卷或补充资料，并说明本次出卷要求。</p>
          <fieldset disabled={!snapshot || state.role !== 'teacher'}>
            <MultiTextbookSelector key={snapshot?.session_id} selection={selection} busy={busy || ['QUEUED','RUNNING','RECONCILING'].includes(snapshot?.task?.status || '')}
              error={state.error} legacyMaterial={legacyMaterial} onSave={state.saveCurriculumSelection}/>
          </fieldset>
          {snapshot && snapshot.files.some(file => file.kind === 'original') && <div className="mt-5 space-y-2" aria-label="已上传材料">
            <h3 className="text-sm font-medium">已上传材料</h3>
            {snapshot.files.filter(file => file.kind === 'original').map(file => <ConversationFileCapsule key={file.id} file={file} snapshot={snapshot} />)}
          </div>}
          <div ref={feedback}><SubmissionFeedback snapshot={snapshot} sending={state.sending} error={state.error} onNext={() => navigate(1)} onExport={onExport} onOpenSession={id => state.select(id)} onRetry={() => state.retryUpload()} retrying={state.busy} /></div>
          <ConversationComposer state={state} />
        </section>
        <section hidden={selected !== 1} aria-label="确认基本信息" className="rounded-2xl bg-white p-4 sm:p-7">
          {snapshot?.workflow_mode === 'draft_first_v1' ? <fieldset disabled={state.role !== 'teacher'}>
            {snapshot.guidance ? <DraftGuidanceCard key={snapshot.session_id} snapshot={snapshot} draft={draft}
              onEditTextbook={() => navigate(0)} onGenerated={() => navigate(2)} />
              : <p className="text-sm text-zinc-600">上传参考卷并完成结构解析后，在这里确认基本信息。</p>}</fieldset>
            : <fieldset disabled={state.role !== 'teacher'}>{snapshot?.guidance && <DraftGuidanceCard key={snapshot.session_id} snapshot={snapshot} draft={draft} onEditTextbook={() => navigate(0)} onGenerated={() => navigate(2)} />}{snapshot?.guidance ? <ConversationGuidanceCard guidance={snapshot.guidance} busy={busy} progressUnavailable={Boolean(state.error) || snapshot.execution_runtime?.ready === false} onRefreshProgress={() => state.load()} selectedTextbook={selectedTextbook} curriculumSelection={selection} structuredCurriculum={snapshot.curriculum_selection_initialized} onEditTextbook={() => navigate(0)}
              reusePlanReady={snapshot.plan_resume?.eligible === true} generationStarted={Boolean(snapshot.workflow?.generation_job_id)}
              onSubmit={state.submitGuidance} interpretation={snapshot.requirements_interpretation} onInterpret={state.interpretRequirements} onConfirmInterpretation={state.confirmRequirements} onReconcile={state.reconcileRequirements} onResume={state.resumeRequirements} onOpenActions={() => { setDetails('actions'); setMoreOpen(true); }} />
              : <p className="text-sm text-zinc-600">上传参考卷并完成结构解析后，在这里确认要求。</p>}</fieldset>}
        </section>
        </>}
        <section hidden={selected !== 2} aria-label="初稿与修改" className="space-y-4">
          {snapshot?.workflow_mode === 'draft_first_v1'
            ? <DraftPaperStage snapshot={snapshot} draft={draft} onBack={() => navigate(1)} onNext={() => selectStep(4)} />
            : <><PlanningRepairStatus snapshot={snapshot} state={state} onEdit={() => navigate(1)} />
              <ConversationLivePaper snapshot={snapshot} />
              <button type="button" onClick={() => navigate(0)} className="rounded-lg border border-emerald-700 px-4 py-2 text-sm text-emerald-800 hover:bg-emerald-50">补充要求或材料</button></>}
          {!draftMode && <details className="mx-4 rounded-xl bg-white p-4"><summary className="cursor-pointer text-sm font-medium">查看处理记录</summary>
            <div className="mt-3 flex h-[28rem] flex-col"><ConversationMessages snapshot={snapshot} busy={busy} state={state} onOpenPanel={openPanel} onExport={onExport} onOpenSession={id => state.select(id)} /></div>
          </details>}
        </section>
        {draftMode && <section hidden={selected !== 4} aria-label="分值"><DraftScoringStage key={snapshot?.session_id} draft={draft} onBack={() => navigate(2)} onNext={() => navigate(3)} /></section>}
        <section hidden={selected !== 3} aria-label="客户定稿与文件" className={draftMode ? '' : 'rounded-2xl bg-white p-4 sm:p-7'}>
          {snapshot?.workflow_mode === 'draft_first_v1' ? <>{draft.paper
            ? <>{selected === 3 && <FinalizeWorkspace snapshot={snapshot} draft={draft} onBack={() => navigate(4)} onEdit={() => navigate(2)} />}</>
            : <p className="text-sm text-zinc-600">先生成初稿并处理评分后再定稿。</p>}
            </>
            : <><h2 className="text-xl font-semibold">检查与导出</h2><p className="mt-2 text-sm text-zinc-600">核对版式和生成文件；检查与教师复核以实际结果为准。</p>
              <WorkbenchRailFiles snapshot={snapshot} busy={busy} state={state} layout={layout} />
              <button type="button" onClick={() => navigate(2)} className="mt-3 text-sm text-emerald-800 underline">查看处理记录和可用导出操作</button></>}
        </section>
        {!topUtilities && <details open={moreOpen} onToggle={event => setMoreOpen(event.currentTarget.open)} className="mt-4 text-sm text-zinc-600"><summary className="cursor-pointer">更多操作与处理记录</summary>
          <div className="mt-3 rounded-xl bg-white p-3"><WorkbenchRailActions snapshot={snapshot} busy={busy} state={state} />
            {details === 'debug' && <WorkbenchRailDebug snapshot={snapshot} />}
          </div>
        </details>}
      </div>
    </div>
  </main>;
}
