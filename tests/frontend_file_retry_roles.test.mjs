import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
let calls=0;
const { NativeFileRetryAction }=loadMentionModule('NativeFileRetryAction',{
  react:{useState:value=>[value,()=>{}]},
  '../../lib/api':{api:{}},
  './semanticRetryRequest':{authorizedRetryPending:()=>false,authorizedRetryOperation:()=>{calls++;return async()=>{};}},
});
const snapshot={session_id:'s',version:1,workflow:{stage:'failed'},generation_file_retry:{eligible:true,generation_job_id:'j'}};
test('reviewer and admin views cannot start local rebuild, even through a direct callback',async()=>{
 for(const role of ['reviewer','admin']){
  const tree=NativeFileRetryAction({snapshot,role,onReload:async()=>{calls++;}});
  const button=treeNodes(tree,'button')[0];assert.equal(button.props.disabled,true);
  await button.props.onClick();assert.equal(calls,0);
 }
});
test('teacher sees enabled recovery and its failed-state panel is expanded',()=>{
 const tree=NativeFileRetryAction({snapshot,role:'teacher',onReload:async()=>{}});
 assert.equal(tree.props.open,true);assert.equal(treeNodes(tree,'button')[0].props.disabled,false);
});
