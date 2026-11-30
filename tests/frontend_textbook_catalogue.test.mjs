import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

function hookHarness(fetch) {
  let slots = [], cursor = 0;
  const react = {
    useState(init) { const i = cursor++; if (!(i in slots)) slots[i] = typeof init === 'function' ? init() : init;
      return [slots[i], next => { slots[i] = typeof next === 'function' ? next(slots[i]) : next; }]; },
    useRef(init) { const i = cursor++; return slots[i] ||= { current: init }; }, useEffect() {},
  };
  const { useFullTextbookCatalogue } = loadMentionModule('useFullTextbookCatalogue', { react, '../../lib/api': { api: { getCurriculumMaterials: fetch } } });
  return () => { cursor = 0; return useFullTextbookCatalogue(); };
}

test('full visible catalogue is requested without a 60-item cutoff, and old search responses cannot overwrite new', async () => {
  const calls = [];
  const render = hookHarness(params => new Promise(resolve => calls.push({params, resolve})));
  const first = render().lookup(''); const second = render().lookup('语文');
  assert.deepEqual(calls[0].params, {mode:'visible'});
  assert.deepEqual(calls[1].params, {mode:'visible', q:'语文'});
  calls[1].resolve({items:[{id:'new'}]}); await second;
  calls[0].resolve({items:[{id:'old'}]}); await first;
  assert.deepEqual(render().items, [{id:'new'}]);
});

test('fetch failure is exposed and retry can request the same search', async () => {
  let count = 0;
  const render = hookHarness(async params => { count++; if (count === 1) throw Error('network'); return {items:[{id:params.q}]}; });
  await render().lookup('数学'); assert.match(render().error, /失败/);
  await render().lookup(render().activeQuery); assert.deepEqual(render().items,[{id:'数学'}]);
});

test('incremental list starts at 30 and load-more preserves the filtered catalogue', () => {
  const books = Array.from({length:65}, (_,i)=>({id:String(i),title:`教材${i}`,dims:{zxxbb:{name:'统编版'}}}));
  let slots=[],cursor=0;
  const react={useState(init){const i=cursor++; if(!(i in slots)) slots[i]=typeof init==='function'?init():init; return [slots[i],v=>{slots[i]=typeof v==='function'?v(slots[i]):v}];},useRef(init){const i=cursor++;return slots[i]||={current:init};},useEffect(){}};
  const { InlineTextbookSelector } = loadMentionModule('InlineTextbookSelector',{react,
    './useFullTextbookCatalogue':{useFullTextbookCatalogue:()=>({items:books,loading:false,error:'',activeQuery:'',lookup(){}})},
    './TextbookDirectoryDialog':{TextbookDirectoryDialog:'Directory'}, './TextbookCoverDialog':{TextbookCover:'Cover'}});
  const render=()=>{cursor=0; return InlineTextbookSelector({items:[],chosen:null,loading:false,error:'',query:'',onQuery(){},onSearch(){},onChoose(){},onRetry(){}})};
  let tree=render(); assert.equal(treeNodes(tree,'button').filter(b=>b.props['aria-label']?.startsWith('查看教材')).length,30);
  treeNodes(tree,'button').find(b=>b.props.children==='加载更多教材').props.onClick(); tree=render();
  assert.equal(treeNodes(tree,'button').filter(b=>b.props['aria-label']?.startsWith('查看教材')).length,60);
});
