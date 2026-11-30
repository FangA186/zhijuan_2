import test from 'node:test';
import assert from 'node:assert/strict';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const {normalizedBox,annotationRequest}=loadMentionModule('previewAnnotations');
const paper={content:{nodes:[{node_id:'q1'},{node_id:'o1'}]}};
const note={id:'n1',revision:2,source:'/current.docx',page:1,box:{x:.1,y:.2,width:.3,height:.1},nodeIds:['q1'],quote:'原题',comment:'修改这段',scope:'content'};
test('region coordinates survive zoom and reverse dragging',()=>{
 const a=normalizedBox({x:20,y:40},{x:80,y:60},{left:0,top:0,width:200,height:200});
 const b=normalizedBox({x:160,y:120},{x:40,y:80},{left:0,top:0,width:400,height:400});
 assert.deepEqual(a,b);
 assert.deepEqual(normalizedBox({x:-10,y:-10},{x:300,y:300},{left:0,top:0,width:200,height:200}),{x:0,y:0,width:1,height:1});
});
test('annotation carries exact node scope, quoted text and comment',()=>{
 const r=annotationRequest([note,{...note,id:'n2',nodeIds:['q1','o1']}],2,'/current.docx',paper);
 assert.equal(r.blocked,false);assert.deepEqual(r.targetIds,['q1','o1']);
 assert.match(r.instruction,/原题/);assert.match(r.instruction,/修改这段/);assert.match(r.instruction,/content_revision/);
});
test('changed content or source prevents submitting old coordinates',()=>{
 assert.equal(annotationRequest([note],3,'/current.docx',paper).blocked,true);
 assert.equal(annotationRequest([note],2,'/other.docx',paper).blocked,true);
});
test('blank comment and unknown binding cannot silently become whole-paper edits',()=>{
 for(const change of [{comment:''},{nodeIds:[]},{nodeIds:['unknown']}])
 assert.equal(annotationRequest([{...note,...change}],2,'/current.docx',paper).blocked,true);
});
test('document scope must be explicitly selected for unbound areas',()=>{
 const r=annotationRequest([{...note,scope:'document',nodeIds:[]}],2,'/current.docx',paper);
 assert.equal(r.blocked,false);assert.deepEqual(r.targetIds,[]);
});
