import test from 'node:test';
import assert from 'node:assert/strict';
import {loadMentionModule} from './frontend_file_mentions_harness.mjs';
const {referencePrintPreview}=loadMentionModule('../../lib/referencePrintPreview');
const paper={content:{revision:1},artifacts:[],spec:{layout_preferences:{source:'reference_major_layout_v1'}}};
const job={job_id:'new',content_revision:1,status:'COMPLETED',teacher_confirmable:true,renderer_current:true,visual_review:{status:'PASS'},quality:{status:'PASS'},previews:[{format:'docx',url:'/word'},{format:'pdf',url:'/pdf'}]};
const api=(prepare)=>({getWorkbenchSession:async()=>({version:42}),getDraftPaper:async()=>paper,prepareDraftLayout:prepare,buildDraftArtifacts:async()=>{throw Error('standard fallback forbidden')}});
test('Word preview reads fresh version and uses source layout only',async()=>{
 const result=await referencePrintPreview(api(async(id,version)=>{assert.equal(version,42);return {...paper,layout:{job:{...job,quality:{status:'REVIEW',checks_id:'word_only'}}}}}),'s','docx',false,'key');
 assert.equal(result.file.download_url,'/word');
});
test('layout failure never falls back to standard export',async()=>{
 await assert.rejects(referencePrintPreview(api(async()=>({...paper,layout:{job:{...job,status:'FAILED',teacher_confirmable:false,error:'绑定失败'}}})),'s','pdf',false,'key'),/绑定失败/);
});
test('missing PDF, stale renderer and changed content are blocked',async()=>{
 for(const change of [{renderer_current:false,teacher_confirmable:false},{content_revision:2},{previews:[]}])
 await assert.rejects(referencePrintPreview(api(async()=>({...paper,layout:{job:{...job,...change}}})),'s','pdf',false,'key'));
});
test('PDF reference explicitly requests source-layout binding and waits for requested format',async()=>{
 const result=await referencePrintPreview({...api(),buildDraftArtifacts:async(id,v,k,c,m,key,pdf)=>{
  assert.equal(pdf,true);assert.equal(m,false);assert.deepEqual(k,['student_docx','student_pdf']);
  return {...paper,artifacts:[{artifact_id:'new',kind:'student_pdf',content_revision:1,status:'READY',download_url:'/pdf'}]};
 }},'s','pdf',true,'key');assert.equal(result.file.download_url,'/pdf');
});
test('admission conflict is not automatically replayed',async()=>{
 let calls=0;await assert.rejects(referencePrintPreview(api(async()=>{calls++;throw Error('conflict')}),'s','pdf',false,'key'),/conflict/);assert.equal(calls,1);
});
test('failed local render reuses mapping without a new model request',async()=>{
 let rebuilds=0;
 const client={...api(async()=>{throw Error('must not call model')}),
 getDraftPaper:async()=>({...paper,layout:{job:{...job,status:'FAILED',teacher_confirmable:false,rebuild_available:true}}}),
 rebuildDraftLayout:async(id,version,old,key)=>{rebuilds++;assert.equal(old,'new');return {...paper,layout:{job:{...job,job_id:'rebuilt'}}}}};
 const result=await referencePrintPreview(client,'s','pdf',false,'key');
 assert.equal(rebuilds,1);assert.equal(result.file.download_url,'/pdf');
});
test('pause and unknown restore state without rebuilding or spending',async()=>{
 for(const status of ['PAUSED','RECONCILING','RUNNING']) {
  const client={...api(async()=>{throw Error('must not admit')}),
   getDraftPaper:async()=>({...paper,layout:{job:{...job,status,teacher_confirmable:false}}}),
   rebuildDraftLayout:async()=>{throw Error('must not rebuild')}};
  const result=await referencePrintPreview(client,'s','pdf',false,'key');
  assert.equal(result.file,null); assert.equal(result.paper.layout.job.status,status);
 }
});
test('completed reviewed same-version candidate downloads without a new job',async()=>{
 const client={...api(async()=>{throw Error('must not admit')}),getDraftPaper:async()=>({...paper,layout:{job}})};
 const result=await referencePrintPreview(client,'s','pdf',false,'key');assert.equal(result.file.download_url,'/pdf');
});
test('a candidate rejected by the server cannot download',async()=>{
 for(const change of [{quality:{status:'FAIL'},teacher_confirmable:false},{teacher_confirmable:false}])
 await assert.rejects(referencePrintPreview(api(async()=>({...paper,layout:{job:{...job,...change}}})),'s','pdf',false,'key'),/预览不可用/);
});

test('teacher-ready PDF with legacy review findings reuses the current candidate',async()=>{
 const old={...job,status:'FAILED',visual_review:{status:'REVIEW'}};
 const client={...api(async()=>{throw Error('must not prepare')}),getDraftPaper:async()=>({...paper,layout:{job:old}})};
 assert.equal((await referencePrintPreview(client,'s','pdf',false,'key')).file.download_url,'/pdf');
});
