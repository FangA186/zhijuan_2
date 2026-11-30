import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {loadMentionModule,treeNodes} from './frontend_file_mentions_harness.mjs';
const react={useRef:()=>({current:null}),useEffect(){}};
test('top utility dialog retains both original panels across tab switches',()=>{
 const {DraftFlowUtilities}=loadMentionModule('DraftFlowUtilities',{react,'lucide-react':{History:'Icon',X:'Icon'},'./WorkbenchDialog':{WorkbenchDialog:'Dialog'}});
 const calls=[];const props={open:true,active:'actions',onOpen:()=>calls.push('open'),onClose:()=>calls.push('close'),onTab:t=>calls.push(t),records:'RECORDS',actions:'ACTIONS',debug:'DEBUG'};
 const tree=DraftFlowUtilities(props);
 treeNodes(tree,'button').find(b=>b.props['aria-haspopup']==='dialog').props.onClick();
 treeNodes(tree,'button').find(b=>b.props.children==='处理记录').props.onClick();
 assert.equal(treeNodes(tree,'button').find(b=>b.props['aria-label']==='关闭操作与记录').props['data-dismiss'],true);
 treeNodes(tree,'Dialog')[0].props.close();
 assert.deepEqual(calls,['open','records','close']);
 const sections=treeNodes(tree,'div').filter(d=>Object.hasOwn(d.props,'hidden'));
 assert.deepEqual(sections.map(d=>[d.props.children,d.props.hidden]),[['RECORDS',true],['ACTIONS',false]]);
 const closed=DraftFlowUtilities({...props,open:false});assert.match(JSON.stringify(closed),/ACTIONS/);
});
test('all draft steps use the top tools; only legacy retains the bottom entry',()=>{
 const source=readFileSync(new URL('../apps/web/src/pages/conversation/WorkbenchFlow.tsx',import.meta.url),'utf8');
 assert.match(source,/topUtilities = draftMode;/);
 assert.match(source,/!draftMode && <details[^]*?查看处理记录/);
 assert.match(source,/!topUtilities && <details[^]*?更多操作与处理记录/);
 assert.match(source,/actions={<WorkbenchRailActions/);assert.match(source,/records={<ConversationMessages/);
});
