import test from 'node:test';
import assert from 'node:assert/strict';
import {loadMentionModule,treeNodes} from './frontend_file_mentions_harness.mjs';
const react={useState:init=>[typeof init==='function'?init():init,()=>{}],useRef:()=>({current:null}),useEffect(){}};
const icons=new Proxy({},{get:()=> 'Icon'});
const n=(id,kind,parent,order,label,text='')=>({node_id:id,kind,parent_id:parent,order,number_label:label,text});
const nodes=[n('s','section',null,0,null,'材料题'),n('q26','question','s',0,'26'),n('g','shared_material','s',1,null),n('q29','question','g',0,'29'),n('q30','question','g',1,'30'),n('b','option','q29',1,'B')];
test('outline follows nested paper order and names selected options as options',()=>{
 const {DraftQuestionOutline,draftSelectionLabel}=loadMentionModule('DraftQuestionOutline');
 const calls=[];const content={nodes};const tree=DraftQuestionOutline({content,selected:['b'],onSelect:id=>calls.push(id)});
 const buttons=treeNodes(tree,'button');assert.deepEqual(buttons.map(b=>b.props.children),['26','29','30']);
 assert.equal(buttons[1].props['aria-pressed'],true);buttons[1].props.onClick();assert.deepEqual(calls,['q29']);
 assert.equal(draftSelectionLabel(content,['b']),'第29题 · B选项');assert.equal(draftSelectionLabel(content,[]),'整份试卷');
});
test('step navigation maps to existing pages without calling a generation action',()=>{
 const {DraftStepNavigation}=loadMentionModule('DraftStepNavigation',{'lucide-react':icons});const calls=[];
 const tree=DraftStepNavigation({selected:2,actual:2,hasContent:true,onSelect:i=>calls.push(i)});
 const buttons=treeNodes(tree,'button');buttons[2].props.onClick();buttons[3].props.onClick();assert.deepEqual(calls,[4,3]);
 assert.equal(buttons[1].props['aria-current'],'step');
 const empty=treeNodes(DraftStepNavigation({selected:0,actual:0,hasContent:false,onSelect(){}}),'button');assert.ok(empty.slice(1).every(b=>b.props.disabled));
});
test('edit and scoring panels keep their own actions and preserve read-only inputs',()=>{
 const {PaperOperationPanel}=loadMentionModule('PaperOperationPanel',{react,'./ScoringProposalSummary':{ScoringProposalSummary:'Summary'}});
 const paper={content:{nodes:[]},operations:[],scoring:{revision:0}};const draft={selected:[],readOnly:true};
 const edit=PaperOperationPanel({paper,draft,mode:'edit'});const buttons=treeNodes(edit,'button');
 assert.ok(buttons.some(b=>b.props.children==='生成修改建议'));assert.ok(!buttons.some(b=>String(b.props.children).includes('评分方案')));
 assert.equal(treeNodes(edit,'textarea')[0].props.disabled,true);
 const score=PaperOperationPanel({paper,draft,mode:'scoring'});assert.ok(treeNodes(score,'button').some(b=>b.props.children==='生成评分方案'));
 assert.ok(!treeNodes(score,'button').some(b=>b.props.children==='生成修改建议'));
});
test('review step cannot silently finalize or download',()=>{
 const {CustomerFinalizePanel}=loadMentionModule('CustomerFinalizePanel',{react,'./DraftLayoutPanel':{DraftLayoutPanel:'Layout'},'./DraftArtifactPanel':{DraftArtifactPanel:'Files'}});
 const tree=CustomerFinalizePanel({paper:{reviews:[],confirmations:[],scoring:null,content:{revision:1}},draft:{},stage:'review'});
 const labels=treeNodes(tree,'button').map(b=>b.props.children);assert.ok(labels.includes('运行AI质量检查'));assert.ok(!labels.some(x=>String(x).includes('定稿')));
});
