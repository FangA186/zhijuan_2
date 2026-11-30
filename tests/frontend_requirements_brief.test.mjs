import test from 'node:test';
import assert from 'node:assert/strict';
import {loadMentionModule,treeNodes} from './frontend_file_mentions_harness.mjs';
const react={useState:init=>[typeof init==='function'?init():init,()=>{}],useRef:v=>({current:v}),useEffect(){}};
const snapshot={session_id:'s',guidance:{known_values:{title:'试卷',region_label:'天津市',duration_minutes:60,purpose:'formal'}},structure:{unresolved:[]},curriculum_selection:{selection_hash:'h',textbooks:[{material_id:'m',title:'教材',node_ids:['a'],selected_units:[]}],allowed_leaf_ids:['a']},draft_first:{}};
const base={snapshot,values:{title:'试卷',region:'天津市天津市',duration_minutes:'60',purpose:'formal'},update(){},policy:'layout_only',onPolicy(){},requirements:'25单选+6材料题',onRequirements(){},uncertain:false,disabled:false,blocked:[],busy:false,error:'',onGenerate(){},onTextbook(){},sources:'sources',messages:'messages',composer:'composer'};
test('brief has no exposed form and explicitly displays known values, no invented source counts',()=>{
 const {DraftRequirementsBrief}=loadMentionModule('DraftRequirementsBrief',{react,'lucide-react':new Proxy({},{get:()=> 'Icon'}),'./DraftBriefEditor':{DraftBriefEditor:'Editor'}});
 const tree=DraftRequirementsBrief(base);
 assert.equal(treeNodes(tree,'select').length,0);assert.equal(treeNodes(tree,'input').length,0);
 assert.equal(treeNodes(tree,'button').find(x=>x.props['aria-label']==='修改目标地区').props.children,'天津市');
 assert.match(JSON.stringify(tree),/25单选\+6材料题/);assert.doesNotMatch(JSON.stringify(tree),/共2题/);
 let calls=0;const blocked=DraftRequirementsBrief({...base,blocked:['先发送材料'],onGenerate(){calls++}});
 assert.equal(treeNodes(blocked,'button').find(x=>x.props.className==='draft-primary').props.disabled,true);assert.equal(calls,0);
});
test('brief generation preserves existing input contract and blocks unsent material or missing parse',()=>{
 const {DraftGuidanceCard}=loadMentionModule('DraftGuidanceCard',{react,'./DraftRequirementsBrief':{DraftRequirementsBrief:'Brief'},'./GuidanceFields':{GuidanceFields:'Fields'},'./SelectedScopeTree':{SelectedScopeTree:'Tree'}});
 let values;const props={snapshot,draft:{enabled:true,readOnly:false,busy:false,error:'',paper:null,generate:v=>{values=v;return Promise.resolve(true)}},onEditTextbook(){},onGenerated(){},brief:{sources:null,messages:null,composer:null}};
 const tree=DraftGuidanceCard(props);assert.equal(tree.type,'Brief');assert.deepEqual(tree.props.blocked,[]);tree.props.onGenerate();assert.equal(values.material_id,'m');assert.equal(values.curriculum_selection_hash,'h');assert.equal(values.reference_question_policy,'strict');
 assert.ok(DraftGuidanceCard({...props,brief:{...props.brief,pending:true}}).props.blocked.some(s=>s.includes('待发送')));
 assert.ok(DraftGuidanceCard({...props,snapshot:{...snapshot,structure:null}}).props.blocked.some(s=>s.includes('解析')));
});
test('missing facts remain empty for a new session',()=>{
 const {guidanceFacts}=loadMentionModule('guidanceFacts');assert.equal(guidanceFacts(null).title,'');assert.equal(guidanceFacts(undefined).region,'');assert.equal(guidanceFacts({known_values:{}}).purpose,'');
});
