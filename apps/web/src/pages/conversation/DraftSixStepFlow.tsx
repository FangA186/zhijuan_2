import { useEffect,useRef,useState } from 'react';
import { api } from '../../lib/api';
import type { useConversation } from './useConversation';
import type { useDraftPaper } from './useDraftPaper';
import { PreparationStage } from './PreparationStage';
import { PaperListDrawer } from './PaperListDrawer';
import { DraftGuidanceCard } from './DraftGuidanceCard';
import { AIGenerationStage } from './AIGenerationStage';
import { DraftPaperStage } from './DraftPaperStage';
import { FinalizeWorkspace } from './FinalizeWorkspace';
import { actualSixStep,restoreSixStep,sixStepAvailable } from './sixStepState';
import { preparationState } from './preparationState';
import { usePreparationAdvance } from './usePreparationAdvance';
import { WorkbenchMotion } from './WorkbenchMotion';
import { WorkbenchStepNav } from './WorkbenchStepNav';
import { useBatchManifest } from './useBatchManifest';
import { useBatchRun } from './useBatchRun';
import { usePaperListContext } from './PaperListContext';
import './sixStepFlow.css';

export function DraftSixStepFlow({state,draft}:{state:ReturnType<typeof useConversation>;draft:ReturnType<typeof useDraftPaper>;onExport?:(type:'student_pdf'|'teacher_pdf'|'json')=>void}) {
 const snapshot=state.snapshot!,paper=draft.paper;
 const paperList=usePaperListContext();
 const listTotal=paperList?.totalPapers||0;
 const batch=useBatchManifest(snapshot,draft.enabled,draft.readOnly,state.load,paperList?.groups);
 const batchRun=useBatchRun(snapshot,draft.enabled && (batch.enabled || listTotal>0),draft.readOnly,state.load);
 const actual=actualSixStep(snapshot,paper,listTotal),[selected,setSelected]=useState(actual),[settingsDirty,setSettingsDirty]=useState(false);
 const viewport=useRef<HTMLDivElement>(null),seen=useRef({session:'',setup:'',generated:0,confirmation:''});
 const navigate=(step:number,force=false)=>{if(step===1&&!force&&!preparationState(snapshot,listTotal).ready)return;setSelected(step);sessionStorage.setItem('workbench-six-step:'+snapshot.session_id,String(step));};
 const onSubmitted=usePreparationAdvance(snapshot,selected,()=>navigate(1,true));
 useEffect(()=>{
  if(!paper)return;
  const current={session:snapshot.session_id,setup:paper.setup?.setup_id||'',generated:paper.setup?.generated_content_revision||0,confirmation:snapshot.draft_first?.confirmation_id||''};
  const generationId=paper.setup?.generation_job_id;
  if(seen.current.session!==current.session){
   let step=restoreSixStep(sessionStorage.getItem('workbench-six-step:'+current.session),sessionStorage.getItem('workbench-step:'+current.session),actual,n=>sixStepAvailable(n,snapshot,paper,false,listTotal));
   const job=paper.setup?.generation_job_id;
   if(current.generated&&job&&step===2&&sessionStorage.getItem('workbench-seen-generation:'+current.session)!==job)step=3;
   if(current.generated&&job&&step>=3)sessionStorage.setItem('workbench-seen-generation:'+current.session,job);
   navigate(step);setSettingsDirty(false);
  }else if(current.setup&&seen.current.setup!==current.setup){navigate(2);setSettingsDirty(false);}
  else if(current.generated&&generationId&&generationId===snapshot.draft_first?.job_id&&sessionStorage.getItem('workbench-seen-generation:'+current.session)!==generationId){
   sessionStorage.setItem('workbench-seen-generation:'+current.session,generationId);navigate(3);
  }
  else if(current.confirmation&&current.confirmation!==seen.current.confirmation)navigate(4);
  seen.current=current;
 },[snapshot.session_id,paper?.setup?.setup_id,paper?.setup?.generated_content_revision,paper?.content?.revision,snapshot.draft_first?.confirmation_id,snapshot.draft_first?.job_id]);
 useEffect(()=>{viewport.current?.scrollTo({top:0});document.querySelector('.six-step-nav [aria-current=step]')?.scrollIntoView({block:'nearest',inline:'center'});},[selected]);
 return <main className="six-flow" data-step={selected}><div className="draft-progress-row">
 <WorkbenchStepNav selected={selected} actual={actual} available={index=>sixStepAvailable(index,snapshot,paper,settingsDirty,listTotal)}
  reason={index=>index===2&&settingsDirty?'请先保存考试设置':!sixStepAvailable(index,snapshot,paper,settingsDirty,listTotal)?index===1?preparationState(snapshot,listTotal).reason:'请先完成前一步':undefined} onSelect={navigate}/></div>
 <div ref={viewport} className="six-flow-viewport">
  {selected>=3&&paper?.content&&paper.setup&&!paper.setup.generated_content_revision&&<p className="six-context-strip" role="status">当前查看上一版试卷；新设置尚未生成新初稿。</p>}
  <WorkbenchMotion key={selected} identity={selected}>
   {selected===0&&<PreparationStage state={state} onNext={()=>navigate(1,true)} onSubmitted={onSubmitted} onDetails={()=>{}}/>}
   {selected===1&&<DraftGuidanceCard key={snapshot.session_id} snapshot={snapshot} draft={draft} batch={batch} settingsOnly onDirtyChange={setSettingsDirty} onEditTextbook={()=>navigate(0)} onGenerated={()=>{setSettingsDirty(false);navigate(2);}}/>}
   {selected===2&&<AIGenerationStage draft={draft} snapshot={snapshot} batch={batch} batchRun={batchRun} onOpenSession={sid=>state.select(sid)} onBack={()=>navigate(1)}/>}
   {selected===3&&<DraftPaperStage snapshot={snapshot} draft={draft} onBack={()=>navigate(2)} onNext={()=>navigate(4)}/>}
   {selected===4&&paper&&<FinalizeWorkspace snapshot={snapshot} draft={draft} onBack={()=>navigate(3)} onEdit={()=>navigate(3)}/>}
  </WorkbenchMotion>
 </div>
 {paperList && <PaperListDrawer open={paperList.drawerOpen} groups={paperList.groups} totalPapers={paperList.totalPapers}
  hasUnsavedForm={selected === 0 && Boolean(paperList.getUnsavedDraft())} undoGroup={paperList.undoGroup}
  busy={paperList.busy || state.busy}
  onEdit={g => { paperList.startEdit(g); if (selected !== 0) navigate(0); }}
  onDelete={id => void paperList.deleteGroup(id)} onUndo={() => void paperList.undoDelete()} onClose={paperList.closeDrawer}
  onProceed={async () => {
    const unsaved = selected === 0 ? paperList.getUnsavedDraft() : null;
    if (unsaved) await paperList.saveDraft(unsaved);
    paperList.closeDrawer();
    const cur = await api.getWorkbenchSession(snapshot.session_id);
    if (!cur.material_understanding && !cur.files.some(f => f.kind === 'original')) {
      await state.manualContinuePreparation(cur.version, []);
    }
    navigate(1, true);
  }} />}
 </main>;
}
