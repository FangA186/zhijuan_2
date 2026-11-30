// Browser-only synthetic transport. This entry never reaches a business API.
import React, {useState} from 'react';
import {createRoot} from 'react-dom/client';
import {useDraftPaper} from '../../apps/web/src/pages/conversation/useDraftPaper';
import {DraftPrintPreview} from '../../apps/web/src/pages/conversation/DraftPrintPreview';
import '../../apps/web/src/index.css';
import '../../apps/web/src/pages/conversation/draftPrintPreview.css';
const params=new URLSearchParams(location.search);
const variant=params.get('state')||'PAUSED';
const role=(params.get('role')||'teacher') as 'teacher';
const storeKey='zhijuan-review-fixture:'+variant+':'+role;
const initial={version:1,status:variant,job_id:'fixture-paused',posts:0};
let state=JSON.parse(sessionStorage.getItem(storeKey)||JSON.stringify(initial));
const persist=()=>sessionStorage.setItem(storeKey,JSON.stringify(state));
const paper=()=>({mode:'draft_first_v1',spec:{layout_preferences:{source:'reference_major_layout_v1'}},
 content:{revision:1,title:'合成验收试卷',nodes:[],status:'EDITABLE_DRAFT'},artifacts:[],operations:[],reviews:[],confirmations:[],content_history:[],scoring:null,
 layout:{selected:null,job:{job_id:state.job_id,status:state.status==='UNKNOWN'?'RECONCILING':state.status,
 content_revision:1,renderer_current:true,previews:[],visual_review:{status:state.status,
 applied_repair_rounds:2,issues:[{page:2,message:'合成夹具：选项需要横排，请核对留白与分页。'}],
 candidate_sha256:'a'.repeat(64),content_revision:1,can_continue:state.status==='PAUSED',
 usage:{total_tokens:1234,runs:3},blocked_reason:state.status==='PAUSED'?'两轮修复后仍有问题。':null}}}});
const snapshot=()=>({session_id:'fixture-layout',workflow_mode:'draft_first_v1',version:state.version,files:[],
 task:{id:state.job_id,status:state.status==='UNKNOWN'?'RECONCILING':state.status,kind:'draft_layout'}});
window.fetch=async(input,options)=>{
 const url=String(input);
 if(!url.includes('/v1/workbench/sessions/fixture-layout')) throw Error('Fixture blocks all non-test requests');
 if(options?.method==='POST'){
  if(!url.endsWith('/continue-review')) throw Error('Unexpected mutation');
  const body=JSON.parse(String(options.body));
  if(body.authorize_model!==true||body.candidate_sha256!=='a'.repeat(64)||body.content_revision!==1) throw Error('Bad continuation binding');
  state.posts++;state.status='RUNNING';state.job_id='fixture-continued';state.version++;persist();
 }
 return new Response(JSON.stringify(url.endsWith('/paper')||options?.method==='POST'?paper():snapshot()),{status:200,headers:{'Content-Type':'application/json'}});
};
function Harness(){
 const [snap,setSnap]=useState(snapshot());
 const draft=useDraftPaper(snap as any,role,async()=>setSnap(snapshot()));
 return <main style={{padding:16}}><h1>隔离浏览器验收 · 合成数据</h1>
 <p>业务模型调用为零；POST 次数：<output>{state.posts}</output></p>
 {draft.paper&&<section role="dialog" aria-label="打印预览" className="draft-tool-dialog draft-print-dialog" style={{position:'relative',margin:'24px auto'}}>
 <h2>打印预览</h2><DraftPrintPreview paper={draft.paper} draft={draft}/></section>}
 </main>;
}
createRoot(document.getElementById('root')!).render(<Harness/>);
