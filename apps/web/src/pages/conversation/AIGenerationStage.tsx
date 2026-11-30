import { difficultyDistribution, difficultyForm, difficultyLabel, difficultySummary } from './difficultyLevels';
import type { StyleMix } from '../../types/draftSetup';
import { PAPER_DELIVERY_LABELS, type PaperDelivery } from '../../types/paperSetup';
import { useEffect, useState } from 'react';
import type { useDraftPaper } from './useDraftPaper';
import type { WorkbenchSnapshot } from '../../types/conversation';
import { StyleSuggestionPanel } from './StyleSuggestionPanel';
import { DraftTaskStatus } from './DraftTaskStatus';
import { BatchGenerationSummary } from './BatchGenerationSummary';
import type { BatchManifestController } from './useBatchManifest';
import type { BatchRunController } from './useBatchRun';
import SpotlightCard from '../../vendor/react-bits/SpotlightCard';

export function AIGenerationStage({draft,snapshot,batch,batchRun,onOpenSession,onBack}:{draft:ReturnType<typeof useDraftPaper>;snapshot:WorkbenchSnapshot;batch?:BatchManifestController;batchRun?:BatchRunController;onOpenSession?:(sid:string)=>void;onBack:()=>void}) {
 if(batch?.enabled && batch.manifest) return <BatchGenerationSummary manifest={batch.manifest} batchRun={batchRun} readOnly={draft.readOnly} onOpenSession={onOpenSession} onBack={onBack}/>;
 const setup=draft.paper?.setup;
 if(!setup)return <div className="six-stage"><h2>请先保存考试设置</h2><button onClick={onBack}>返回考试设置</button></div>;
 const advice=setup.advice,values=setup.values;
 const delivery=(values.paper_delivery as Partial<PaperDelivery>|undefined)?.mode || draft.paper?.spec.paper_delivery?.mode || 'separate';
 const difficulty=difficultyForm(values.difficulty_level, values.difficulty_distribution);
 const stylePreference=String(values.style_preference || draft.paper?.spec?.style_preference || advice?.prompt || '').trim();
 const adoptedSummary=setup.accepted_styles?.items?.length
  ? setup.accepted_styles.items.map(item=>`${item.label} ${item.percent}%`).join(' · ') : '';
 const initialMix:StyleMix=(setup.style_decision==='pending'?advice?.suggestion?.styles:setup.accepted_styles)||{mode:'exclusive',items:[]};
 const [styles,setStyles]=useState<StyleMix>(initialMix);
 useEffect(()=>{setStyles(initialMix);},[setup.setup_id,advice?.job_id,setup.style_decision,setup.accepted_styles]);
 const generating=setup.generation_job_id===snapshot.task?.id&&['QUEUED','RUNNING','RECONCILING','FAILED','PAUSED','CANCELLED'].includes(snapshot.task?.status||'');
 const runtimeReady=snapshot.execution_runtime?.ready!==false;
 const pending=setup.style_decision==='pending';
 const disabled=draft.readOnly||draft.busy||setup.stale;
 const total=styles.items.reduce((sum,item)=>sum+item.percent,0);
 const uniqueNames=new Set(styles.items.map(item=>item.label?.trim())).size===styles.items.length;
 const invalid=!uniqueNames||total>100||styles.items.some(item=>!item.label?.trim()||!Number.isInteger(item.percent)||item.percent<1||item.percent>100);
 const canAdopt=advice?.status==='COMPLETED'&&Boolean(advice?.suggestion)&&styles.items.length>0&&!invalid;
 const hasAdvicePanel=Boolean(advice && (['QUEUED','RUNNING','RECONCILING'].includes(advice.status) || advice.error || advice.suggestion));
 const startBlocked=pending?'请先采用建议或选择不限风格':!runtimeReady?'出题服务暂不可用，请重新读取状态':'';

 return <div className="six-stage"><header className="six-heading"><h2>开始出题</h2></header>
  {setup.stale&&<p role="alert" className="draft-error">教材、材料或要求已变化，请返回考试设置重新保存。</p>}
  <div className={hasAdvicePanel ? 'six-generation-grid' : 'six-generation-single'}>
   <SpotlightCard className="six-exam-summary !p-6" theme="light" spotlightColor="rgba(30, 41, 59, 0.08)" borderGlow={0} grain={0} intensity={0.25}>
    <h3>本次出题信息</h3><strong>{String(values.title||'新试卷')}</strong>
    <dl>
     <dt>教材范围</dt><dd>{snapshot.curriculum_selection?.textbooks.map(b=>b.title).join(' · ')||'已确认范围'}</dd>
     <dt>考试时长</dt><dd>{String(values.duration_minutes)} 分钟</dd>
     <dt>难度</dt><dd>{difficultyLabel(difficulty.difficulty_level)}<br/><small>{difficultySummary(difficultyDistribution(difficulty))}</small></dd>
     <dt>作答方式</dt><dd>{PAPER_DELIVERY_LABELS[delivery]}</dd>
     <dt>出题偏好</dt><dd>{stylePreference || adoptedSummary || '不限风格'}{stylePreference && adoptedSummary ? <><br/><small>{adoptedSummary}</small></> : null}</dd>
    </dl>
    <div className="six-summary-actions">
     <button type="button" onClick={onBack}>修改设置</button>
     {stylePreference && <button type="button" disabled={disabled||!runtimeReady}
      onClick={()=>void draft.adviseStyles(setup.setup_id, stylePreference, advice?.suggestion?styles:undefined)}>
      按偏好生成风格建议
     </button>}
    </div>
   </SpotlightCard>
   {hasAdvicePanel && <section className="six-style-advisor"><h3>AI 风格比例建议</h3>
    {advice&&['QUEUED','RUNNING'].includes(advice.status)&&<p role="status">正在拟定风格建议…</p>}
    {advice?.status==='RECONCILING'&&<p role="alert">建议结果待核对，请重新读取状态；不会重复调用。</p>}
    {advice?.error&&<p role="alert">{advice.error}</p>}
    {advice?.suggestion&&<StyleSuggestionPanel styles={styles} total={total} invalid={invalid} disabled={disabled} onChange={setStyles}/>}
    <div className="six-suggestion-commit">
      <button type="button" className="six-link-button" disabled={disabled} onClick={()=>void draft.chooseStyles(setup.setup_id,null,null,true)}>不限风格</button>
      <button type="button" className="six-primary" disabled={disabled||!canAdopt} onClick={()=>void draft.chooseStyles(setup.setup_id,advice!.job_id,styles)}>采用建议</button>
    </div>
   </section>}
  </div>
  {!runtimeReady&&<p role="status">{snapshot.execution_runtime?.message||'出题服务暂不可用，请稍后重新读取状态'}</p>}
  {draft.error&&<p role="alert" className="draft-error">{draft.error}</p>}
  {generating&&<DraftTaskStatus snapshot={snapshot}/>}
  <footer className="six-footer"><button onClick={onBack}>← 上一步</button>
    <button className="six-primary" title={startBlocked||undefined} disabled={disabled||pending||!runtimeReady} onClick={()=>void draft.startPrepared(setup.setup_id)}>开始出题 →</button></footer>
 </div>;
}
