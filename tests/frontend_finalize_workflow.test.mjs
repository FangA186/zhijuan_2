import test from 'node:test';
import assert from 'node:assert/strict';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const { finalizeState, FINAL_KINDS } = loadMentionModule('finalizeState');
const { createFinalizeAction } = loadMentionModule('finalizeAction');
function paper() {
  return { spec:{layout_preferences:{source:'reference_major_layout_v1'}}, content:{revision:1,status:'EDITABLE_DRAFT'},
    scoring:{items:[],revision:2,content_revision:1,status:'PROPOSED',calculation:{maximum_x100:10000,unknown_item_ids:[]}},
    layout:{selected:null,job:null},confirmations:[],artifacts:[],reviews:[] };
}
function preview(p) {p.layout.job={job_id:'layout',teacher_confirmable:true,status:'COMPLETED',renderer_current:true,content_revision:1,
  quality:{status:'PASS',issues:[]},visual_review:{status:'PASS'},previews:[{format:'docx',url:'/preview'}]};return p;}
function adopted(p) {p.layout.selected={source_job_id:'layout',strategy:'reference_major_layout_v1',content_revision:1,stale:false};return p;}
function confirmed(p) {p.confirmations=[{confirmation_id:'confirm',status:'CONFIRMED',content_revision:1,scoring_revision:2,scoring_not_applicable:false}];return p;}

test('confirmation without a valid adopted layout cannot unlock file generation',()=>{
  const s=finalizeState(confirmed(paper()));assert.equal(s.step,1);assert.equal(s.confirmation,undefined);
});
test('missing fonts remain visible and block confirmation despite Word preview',()=>{
  const p=preview(paper());p.layout.job.quality={status:'REVIEW',issues:['服务器缺少原字体：Noto']};
  const s=finalizeState(p);assert.equal(s.prepared,false);assert.match(s.layoutReason,/Noto/);assert.equal(s.step,1);
});
test('stale content or renderer never presents a current preview pass',()=>{
  for(const change of [{content_revision:0},{renderer_current:false}]) {
    const p=preview(paper());Object.assign(p.layout.job,change);assert.equal(finalizeState(p).prepared,false);
  }
});
test('ready unadopted preview makes confirmation the next step',()=>{
  const s=finalizeState(preview(paper()));assert.equal(s.step,2);assert.equal(s.confirmReason,'');assert.equal(s.layoutApplied,false);
});
test('teacher may confirm a current preview with advisory findings or optional review paused',()=>{
  for (const [status,review] of [['FAILED','REVIEW'],['COMPLETED','REVIEW'],['PAUSED','PAUSED']]) {
    const p=preview(paper());
    Object.assign(p.layout.job,{status,visual_review:{status:review}});
    assert.equal(finalizeState(p).step,2);
    p.layout.job.teacher_confirmable=false;
    assert.equal(finalizeState(p).prepared,false);
  }
});
test('partial artifacts expose only current confirmed files and wait for teacher answers',()=>{
  const p=confirmed(adopted(preview(paper())));
  p.artifacts=FINAL_KINDS.map(kind=>({kind,status:kind.startsWith('teacher')?'BUILDING':'READY',download_url:'/download',
    confirmation_id:'confirm',content_revision:1,scoring_revision:2}));
  p.artifacts.unshift({kind:'student_docx',status:'READY',confirmation_id:'old',download_url:'/old'});
  const s=finalizeState(p);assert.equal(s.step,3);assert.equal(s.allReady,false);assert.equal(s.building,true);
  assert.equal(s.artifacts.length,6);assert.ok(!s.artifacts.some(a=>a.download_url==='/old'));
});
test('score changes invalidate old confirmations and existing files',()=>{
  const p=confirmed(adopted(preview(paper())));p.scoring.revision=3;
  const s=finalizeState(p);assert.equal(s.confirmation,undefined);assert.equal(s.artifacts.length,0);
});
test('explicit standard layout survives content changes but requires current preview',()=>{
  const p=paper();p.content.revision=2;p.scoring.content_revision=2;
  p.spec.layout_preferences.source='standard_draft_v1';p.layout.selected={strategy:'standard_draft_v1',content_revision:1,stale:false};
  assert.equal(finalizeState(p).prepared,false);
  p.artifacts=[{kind:'student_docx',status:'READY',content_revision:2,scoring_revision:2,confirmation_id:null,download_url:'/new'}];
  assert.equal(finalizeState(p).prepared,true);
});
function client(p) {
  const calls=[];
  return {calls,adoptDraftLayout:async(...args)=>{calls.push(['adopt',...args]);return adopted(p);},
    getWorkbenchSession:async()=>({version:11}),getDraftPaper:async()=>p,
    confirmDraft:async(...args)=>{calls.push(['confirm',...args]);return confirmed(p);}};
}
test('combined action adopts before confirming using the fresh session version',async()=>{
  const p=preview(paper()),c=client(p);await createFinalizeAction(c,'sid',10,p,'layout',false,[])('key');
  assert.equal(c.calls[0][0],'adopt');assert.equal(c.calls[0][2],10);
  assert.equal(c.calls[1][0],'confirm');assert.equal(c.calls[1][2],11);
  assert.equal(c.calls[1][3].base_scoring_revision,2);
});
test('lost confirmation response retries exact version/key and does not readopt',async()=>{
  const p=preview(paper()),c=client(p);let count=0;
  c.confirmDraft=async(...args)=>{c.calls.push(['confirm',...args]);if(!count++)throw Error('network');return p;};
  const action=createFinalizeAction(c,'sid',10,p,'layout',false,[]);
  await assert.rejects(action('key'),/network/);await action('key');
  assert.deepEqual(c.calls[1],c.calls[2]);assert.equal(c.calls.filter(a=>a[0]==='adopt').length,1);
});
test('failed adoption never confirms and retries exact adoption identity',async()=>{
  const p=preview(paper()),c=client(p);let count=0;
  c.adoptDraftLayout=async(...args)=>{c.calls.push(['adopt',...args]);if(!count++)throw Error('network');return adopted(p);};
  const action=createFinalizeAction(c,'sid',10,p,'layout',false,[]);
  await assert.rejects(action('key'),/network/);assert.equal(c.calls.length,1);await action('key');
  assert.deepEqual(c.calls[0],c.calls[1]);assert.equal(c.calls[2][0],'confirm');
});
test('concurrent content change aborts confirmation after adoption',async()=>{
  const p=preview(paper()),c=client(p);const action=createFinalizeAction(c,'sid',10,p,'layout',false,[]);
  c.getDraftPaper=async()=>({...adopted(p),content:{revision:2}});
  await assert.rejects(action('key'),/已变化/);assert.equal(c.calls.length,1);
});

test('PDF reference requires both current student preview formats before confirmation',()=>{
  const p=paper();p.spec.layout_preferences.source='reference_pdf_major_v1';
  p.layout.selected={strategy:'reference_pdf_major_v1',content_revision:1,stale:false};
  p.artifacts=[{kind:'student_docx',status:'READY',content_revision:1,scoring_revision:2,download_url:'/word'}];
  assert.equal(finalizeState(p).prepared,false);
  p.artifacts.push({...p.artifacts[0],kind:'student_pdf',download_url:'/pdf'});
  assert.equal(finalizeState(p).step,2);
  assert.equal(finalizeState(p,'standard').prepared,false);
});
test('a superseded score version cannot supply a missing standard preview',()=>{
  const p=confirmed(paper());
  p.layout.selected={strategy:'standard_draft_v1',content_revision:1,stale:false};
  p.scoring.revision++;
  const state=finalizeState(p,'standard');
  assert.equal(Boolean(state.prepared),false);
  assert.equal(state.confirmation,undefined);
});

test('combined paper exports four files without a separate answer card',()=>{
 const p=confirmed(adopted(preview(paper())));p.spec.paper_delivery={mode:'combined'};
 p.artifacts=FINAL_KINDS.filter(k=>!k.startsWith('answer_sheet')).map(kind=>({kind,status:'READY',download_url:'/file',confirmation_id:'confirm',content_revision:1,scoring_revision:2}));
 const state=finalizeState(p);assert.equal(state.finalKinds.length,4);assert.equal(state.allReady,true);
 assert.equal(state.fileGroups[0].name,'题卡合一试卷');assert.ok(!state.fileGroups.some(g=>g.prefix==='answer_sheet'));
});
