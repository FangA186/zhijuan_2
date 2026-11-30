import assert from 'node:assert/strict';
import test from 'node:test';
import {loadMentionModule,treeNodes} from './frontend_file_mentions_harness.mjs';
const primary={id:'a',title:'Book A',dims:{zxxxk:{name:'英语'},zxxnj:{name:'七年级'},zxxcc:{name:'上册'}}};
const selection={schema_version:1,selection_hash:'frozen-selection',textbooks:[{material_id:'a',title:'Book A',node_ids:['x']},{material_id:'b',title:'Book B',node_ids:['y']}],allowed_leaf_ids:['a:x','b:y'],catalogue:{}};
test('stage two submits the saved selection identity and does not ask for another text scope',()=>{
 let sent;
 const {ConversationGuidanceCard}=loadMentionModule('ConversationGuidanceCard',{
  './RequirementsReview': {RequirementsReview:'Review'},
  react:{useState:init=>[typeof init==='function'?init():init,()=>{}],useRef:init=>({current:init}),useEffect(){}},
  './GuidanceFields':{GuidanceFields:'Fields'},'./InlineTextbookSelector':{InlineTextbookSelector:'Picker'},
  './useTextbookSelection':{useTextbookSelection:()=>({chosen:primary,items:[],loading:false,query:'',setQuery(){},lookup(){},choose(){}})},
 });
 const guidance={stage:'ready_for_input',blocking_reasons:[],source_completeness:{complete:true,pages:1},
  known_values:{title:'Test',region_label:'广东省深圳市',purpose:'formal',duration_minutes:60,total_score_x100:10000},template_summary:{title:'Test'}};
 const tree=ConversationGuidanceCard({guidance,curriculumSelection:selection,structuredCurriculum:true,selectedTextbook:primary,onEditTextbook(){},onSubmit(){},onInterpret:v=>sent=v,onConfirmInterpretation(){}});
 assert.equal(treeNodes(tree,'Fields')[0].props.hideScope,true);
 assert.equal(treeNodes(tree,'Picker').length,0);
 const button=treeNodes(tree,'button').find(x=>x.props.children==='理解并整理要求（调用AI）');
 assert.equal(button.props.disabled,false);button.props.onClick();
 assert.equal(sent.curriculum_selection_hash,'frozen-selection');assert.equal(sent.material_id,'a');
 assert.equal(sent.textbook,'Book A');assert.ok(JSON.stringify(tree).includes('Book B'));
});
