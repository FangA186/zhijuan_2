import assert from 'node:assert/strict';
import test from 'node:test';
import {loadMentionModule,treeNodes} from './frontend_file_mentions_harness.mjs';
const {DraftPaperStage}=loadMentionModule('DraftPaperStage',{
 react:{useState:(value)=>[value,()=>{}],useRef:()=>({current:null})},
 'lucide-react':{Sparkles:'Icon',ArrowRight:'Icon'},
 './draftWorkspace.css':{},
 './DraftQuestionOutline':{DraftQuestionOutline:'Outline',draftSelectionLabel:()=>''},
 './DraftWorkspaceTools':{DraftWorkspaceTools:'Tools'},
 './PaperNodeView':{PaperNodeView:'Node',selectionPath:()=>''},
 './PaperOperationPanel':{PaperOperationPanel:'Operations'},
 './DraftArtifactPanel':{DraftArtifactPanel:'Artifacts'},
 './DraftTaskStatus':{DraftTaskStatus:'TaskStatus'},
 './DraftLayoutPanel':{DraftLayoutPanel:'Layout'},
});
test('all top-level sections render in explicit order',()=>{
 const nodes=[{node_id:'b',parent_id:null,order:1},{node_id:'q',parent_id:'a',order:0},{node_id:'a',parent_id:null,order:0}];
 const draft={enabled:true,selected:[],paper:{spec:{},content:{nodes,title:'test',revision:1,status:'EDITABLE_DRAFT',completeness_issues:[]},content_history:[]}};
 const tree=DraftPaperStage({snapshot:{files:[]},draft});
 assert.deepEqual(treeNodes(tree,'Node').map(x=>x.props.node.node_id),['a','b']);
});
test('generation with no content renders task progress instead of start-again instruction',()=>{
 const tree=DraftPaperStage({snapshot:{files:[],task:{status:'RUNNING',stage:'draft_generation'}},draft:{enabled:true,paper:{content:null}}});
 assert.equal(tree.type,'TaskStatus');
});
