import { useRef } from 'react';
import { UserRound } from 'lucide-react';
import type { useConversation } from './useConversation';
import type { useDraftPaper } from './useDraftPaper';
import { DraftGuidanceCard } from './DraftGuidanceCard';
import { DraftRequirementSources } from './DraftRequirementSources';
import { ConversationComposer } from './ConversationComposer';
import { SubmissionFeedback } from './SubmissionFeedback';
import { MessageFileReferences } from './MessageFileReferences';
import './draftRequirements.css';
export function DraftRequirementsStage({state,draft,onGenerated,onExport}: {
  state:ReturnType<typeof useConversation>;draft:ReturnType<typeof useDraftPaper>;onGenerated:()=>void;
  onExport:(type:'student_pdf'|'teacher_pdf'|'json')=>void;
}) {
  const bookButton=useRef<HTMLButtonElement>(null);
  const snapshot=state.snapshot;
  if(!snapshot)return <p>正在读取本次会话…</p>;
  const messages=snapshot.messages.filter(m=>m.role==='user');
  const task=snapshot.task;
  const processing=task&&['QUEUED','RUNNING','RECONCILING','FAILED','CANCELLED','PARTIAL_FAILED','PAUSED'].includes(task.status);
  return <><header className="wb-stage-title"><h2 id="wb-first-title" tabIndex={-1}>教材与命题要求</h2></header>
    <DraftRequirementSources state={state} bookButton={bookButton}/>
    <DraftGuidanceCard key={snapshot.session_id} snapshot={snapshot} draft={draft} onEditTextbook={()=>bookButton.current?.click()} onGenerated={onGenerated}
    brief={{pending:Boolean(state.text.trim() || state.files.length),sources:null,
      messages:<>{!processing && (messages.length ? <><div className="requirements-user-message"><UserRound size={22}/><div><strong>我的要求</strong><MessageFileReferences message={messages[messages.length-1]} snapshot={snapshot}/></div></div>
        {messages.length>1&&<details className="requirements-history"><summary>此前的命题要求（{messages.length-1}条）</summary>{messages.slice(0,-1).map(m=><MessageFileReferences key={m.id} message={m} snapshot={snapshot}/>)}</details>}</>
        : null)}
        {processing&&<SubmissionFeedback snapshot={snapshot} sending={state.sending} error={state.error} onNext={()=>{}} onExport={onExport} onOpenSession={id=>state.select(id)} onRetry={state.role==='teacher' ? ()=>state.retryUpload() : undefined} retrying={state.busy}/>}</>,
      composer:<ConversationComposer state={state} brief/>}} /></>;
}
