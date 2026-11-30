import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

test('unavailable directory remains visible as an error and cannot be selected',()=>{
 let slots=[],cursor=0,effects=[];let requests=0,selected=0;
 const react={useState(init){const i=cursor++;if(!(i in slots))slots[i]=init;return [slots[i],v=>{slots[i]=typeof v==='function'?v(slots[i]):v}];},useRef(init){const i=cursor++;return slots[i]||={current:init};},useEffect(fn){effects.push(fn)}};
 const {TextbookDirectoryDialog}=loadMentionModule('TextbookDirectoryDialog',{react,'lucide-react':{X:'X',BookOpen:'BookOpen'},'../../lib/api':{api:{getMaterialChapterTree(){requests++;throw Error('must not request unavailable tree')}}}});
 const props={material:{id:'blocked',title:'教材',chapter_status:'FAILED'},onClose(){},onChoose(){selected++}};
 const render=()=>{cursor=0;effects=[];return TextbookDirectoryDialog(props)};
 render();effects.forEach(fn=>fn());const tree=render();
 assert.match(JSON.stringify(tree),/拒绝访问/);
 const select=treeNodes(tree,'button').find(node=>JSON.stringify(node.props.children).includes('使用这本教材'));
 assert.equal(select.props.disabled,true);assert.equal(requests,0);assert.equal(selected,0);
});
