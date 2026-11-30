import test from 'node:test';
import assert from 'node:assert/strict';
import {loadMentionModule} from './frontend_file_mentions_harness.mjs';
const {preparationState}=loadMentionModule('preparationState');
const {sixStepAvailable,actualSixStep,restoreSixStep}=loadMentionModule('sixStepState');
const base=()=>({messages:[{role:'user',execution:{status:'APPLIED'}}],files:[{kind:'original'}],structure:{template_id:'t',sections:[{}]},draft_first:{},guidance:{stage:'ready_for_input'},task:{id:'parse',kind:'template_parse',status:'COMPLETED',stage:'done'}});
test('receipt, old structure and stored step cannot bypass pending or failed parsing',()=>{
 for(const status of ['QUEUED','RUNNING','RECONCILING','FAILED','PARTIAL_FAILED','CANCELLED','PAUSED','UNKNOWN']){
  const s=base();s.task.status=status;
  assert.equal(preparationState(s).ready,false,status);
  assert.equal(sixStepAvailable(1,s,null),false,status);
  assert.equal(actualSixStep(s,null),0,status);
  assert.equal(restoreSixStep('1',null,0,n=>sixStepAvailable(n,s,null)),0,status);
 }
});
test('completion needs a source result and applied requirements',()=>{
 const s=base();assert.equal(preparationState(s).ready,true);
 s.structure={};assert.equal(preparationState(s).ready,false);
 s.structure=null;assert.equal(preparationState(s).ready,false);
 s.mineru_outline={template_id:'t',headings:['栏目']};assert.equal(preparationState(s).ready,true);
 s.messages[0].execution.status='PENDING';assert.equal(preparationState(s).ready,false);
 s.messages[0].execution.status='REJECTED';assert.equal(preparationState(s).ready,false);
});
test('an empty session cannot advance and old content remains readable',()=>{
 const empty={messages:[],files:[],draft_first:{}};assert.equal(preparationState(empty).ready,false);
 const s=base();s.task.status='RUNNING';const paper={content:{revision:1},setup:{stale:false}};
 assert.equal(sixStepAvailable(2,s,paper),false);assert.equal(sixStepAvailable(3,s,paper),true);
});
test('completed MinerU outline can proceed despite legacy parsing guidance, but never while running',()=>{
 const s=base();s.structure=null;s.mineru_outline={template_id:'t',headings:['栏目']};s.guidance.stage='parsing';
 assert.equal(preparationState(s).ready,true);
 s.task.status='RUNNING';assert.equal(preparationState(s).ready,false);
});
