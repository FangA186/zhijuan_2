import test from 'node:test';
import assert from 'node:assert/strict';
import {loadMentionModule} from './frontend_file_mentions_harness.mjs';
const {sixSteps,sixStepAvailable,actualSixStep,restoreSixStep}=loadMentionModule('sixStepState');
const s={messages:[],files:[],draft_first:{}};
test('six stages separate settings generation and editing',()=>{assert.equal(sixSteps.length,6);assert.equal(sixSteps[2],'AI 出题');assert.equal(actualSixStep(s,null),0);assert.equal(sixStepAvailable(1,s,null),false);});
test('saved setup unlocks generation but cannot unlock empty editor',()=>{const p={setup:{stale:false},content:null};assert.equal(sixStepAvailable(2,s,p),true);assert.equal(sixStepAvailable(3,s,p),false);assert.equal(sixStepAvailable(2,s,p,true),false);assert.equal(actualSixStep(s,p),2);});
test('old persisted indexes map to the same user task',()=>{assert.equal(restoreSixStep(null,'2',0,()=>true),3);assert.equal(restoreSixStep(null,'3',0,()=>true),5);assert.equal(restoreSixStep(null,'4',0,()=>true),4);assert.equal(restoreSixStep(null,'1',0,()=>true),1);});
test('stale configuration cannot start generation and invalid saved step falls back',()=>{const p={setup:{stale:true},content:null};assert.equal(sixStepAvailable(2,s,p),false);assert.equal(actualSixStep(s,p),1);assert.equal(restoreSixStep('5',null,1,n=>n<2),1);});
