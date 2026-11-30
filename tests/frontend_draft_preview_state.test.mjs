import test from 'node:test';
import assert from 'node:assert/strict';
import {draftPreviewState} from '../apps/web/src/lib/draftPreviewState.ts';
const file = extra => ({kind:'student_pdf',status:'READY',content_revision:2,scoring_revision:3,download_url:'/pdf',...extra});
const paper = extra => ({content:{revision:2},scoring:{revision:3},artifacts:[],...extra});
const job = extra => ({status:'COMPLETED',renderer_current:true,content_revision:2,previews:[{format:'pdf',url:'/layout'}],...extra});
test('restores persisted PDF/image or standard artifact without a Word layout job',()=>{
 assert.equal(draftPreviewState(paper({artifacts:[file()]}),'pdf').url,'/pdf');
});
test('restores Word reference candidate with explicit candidate label',()=>{
 const state=draftPreviewState(paper({layout:{job:job()}}),'pdf');
 assert.equal(state.url,'/layout');assert.match(state.message,/候选/);
});
test('does not reuse old content, scores, bindings or renderer',()=>{
 for(const artifact of [file({content_revision:1}),file({scoring_revision:2}),file({status:'STALE'})])
  assert.equal(draftPreviewState(paper({artifacts:[artifact]}),'pdf').url,undefined);
 for(const j of [job({content_revision:1}),job({renderer_current:false})])
  assert.equal(draftPreviewState(paper({layout:{job:j}}),'pdf').status,'STALE');
 assert.equal(draftPreviewState(paper({artifacts:[file()],layout:{selected:{stale:true}}}),'pdf').url,undefined);
});
test('shows latest failure instead of older ready file',()=>{
 const state=draftPreviewState(paper({artifacts:[file({status:'FAILED',error:'转换失败'}),file()]}),'pdf');
 assert.equal(state.status,'FAILED');assert.equal(state.message,'转换失败');assert.equal(state.url,undefined);
});
test('empty, queued, building and missing URLs are distinct',()=>{
 assert.equal(draftPreviewState(paper(),'pdf').status,'EMPTY');
 for(const status of ['QUEUED','BUILDING']) assert.equal(draftPreviewState(paper({artifacts:[file({status})]}),'pdf').status,status);
 assert.equal(draftPreviewState(paper({artifacts:[file({download_url:null})]}),'pdf').status,'REVIEW');
});
test('interrupted artifact task does not stay spinning',()=>{
 assert.equal(draftPreviewState(paper({artifacts:[file({status:'QUEUED'})]}),'pdf',{stage:'artifacts',status:'RECONCILING'}).status,'REVIEW');
});
test('final files and other formats do not masquerade as draft downloads',()=>{
 assert.equal(draftPreviewState(paper({artifacts:[file({confirmation_id:'final'})]}),'pdf').status,'EMPTY');
 assert.equal(draftPreviewState(paper({artifacts:[file()]}),'docx').status,'EMPTY');
});
