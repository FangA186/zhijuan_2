import test from 'node:test';
import assert from 'node:assert/strict';
import {loadMentionModule} from './frontend_file_mentions_harness.mjs';
function render(status, values=[], sending=false) {
 let index=0, reads=0;
 const {WorkbenchTaskOverlay}=loadMentionModule('WorkbenchTaskOverlay',{
  react:{useState:initial=>[index<values.length?values[index++]:typeof initial==='function'?initial():initial,()=>{}],useEffect:()=>{}},
  'lucide-react':{RefreshCw:'icon'},'./WorkbenchDialog':{WorkbenchDialog:'dialog'},
  './TaskLineAnimation':{TaskLineAnimation:'animation'},'./workbenchTaskOverlay.css':{},
 });
 const state={snapshot:{session_id:'s',workflow_mode:'draft_first_v1',task:{id:'t',status,created_at:'2026-01-01T00:00:00Z'}},
  sending,busy:false,error:'',load:()=>{reads++;}};
 return {tree:WorkbenchTaskOverlay({state}),reads:()=>reads};
}
function nodes(tree,type) {
 if (!tree||typeof tree!=='object') return [];
 if(Array.isArray(tree)) return tree.flatMap(t=>nodes(t,type));
 return [...(tree.type===type?[tree]:[]),...nodes(tree.props?.children,type)];
}
test('refreshing an unknown task shows a nonblocking notice, not a running dialog',()=>{
 const {tree}=render('RECONCILING');
 assert.notEqual(tree.type,'dialog');
 assert.equal(tree.props.role,'status');
 assert.doesNotMatch(JSON.stringify(tree),/已用时|已等待/);
});
test('unknown notice only offers read-only refresh and explicitly opened details',()=>{
 const result=render('RECONCILING');
 const buttons=nodes(result.tree,'button');
 assert.equal(buttons.length,2);
 buttons[0].props.onClick();
 assert.equal(result.reads(),1);
 assert.match(JSON.stringify(buttons[1]),/查看任务详情/);
});
test('actual queued and running work retain their processing dialog',()=>{
 for(const status of ['QUEUED','RUNNING']) assert.equal(render(status).tree.type,'dialog');
});
test('a new explicit submission still has progress feedback',()=>{
 assert.equal(render('RECONCILING',[],true).tree.type,'dialog');
});
test('explicit unknown details have no running timer, and remount returns to notice',()=>{
 const opened=render('RECONCILING',['','s:t:unknown',Date.now()]).tree;
 assert.equal(opened.type,'dialog');
 assert.equal(opened.props.title,'任务结果待核对');
 assert.doesNotMatch(JSON.stringify(opened),/已用时|已等待/);
 assert.notEqual(render('RECONCILING').tree.type,'dialog');
});
