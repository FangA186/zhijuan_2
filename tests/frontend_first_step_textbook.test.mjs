import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';

function harness(fetch, storage=new Map()) {
 let slots=[],cursor=0,effects=[];
 const react={useState(init){const i=cursor++;if(!(i in slots))slots[i]=init;return [slots[i],v=>{slots[i]=typeof v==='function'?v(slots[i]):v}];},useRef(init){const i=cursor++;return slots[i]||={current:init};},
 useEffect(fn,deps){const i=cursor++;if(!slots[i]||deps.some((v,j)=>v!==slots[i][j])){slots[i]=deps;effects.push(fn)}}};
 const {useFirstStepTextbook}=loadMentionModule('useFirstStepTextbook',{react,'../../lib/api':{api:{getCurriculumMaterial:fetch}}});
 return {storage,render(sid,initial){globalThis.localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,v)};cursor=0;const value=useFirstStepTextbook(sid,initial);effects.splice(0).forEach(fn=>fn());return value}};
}
const book={id:'a',title:'A',isVisible:true,chapter_status:'OK'};
test('selection is scoped to the session and saved as an ID, not trusted book data',()=>{
 const h=harness(async()=>null);h.render('one').choose(book);
 assert.equal(h.render('one').chosen.id,'a');assert.equal(h.render('two').chosen,null);
 assert.deepEqual(JSON.parse(h.storage.get('zhijuan:textbook-draft:one')),{material_id:'a',based_on:null});
});
test('restore uses fresh API metadata and cannot overwrite a newer manual choice',async()=>{
 let resolve;const storage=new Map([['zhijuan:textbook-draft:one',JSON.stringify({material_id:'old',based_on:null})]]);
 const h=harness(()=>new Promise(r=>resolve=r),storage);h.render('one');h.render('one').choose(book);
 resolve({summary:{...book,id:'old'}});await Promise.resolve();
 assert.equal(h.render('one').chosen.id,'a');
});
test('a new server confirmation invalidates a local draft based on an old confirmation',()=>{
 const storage=new Map([['zhijuan:textbook-draft:one',JSON.stringify({material_id:'draft',based_on:'old'})]]);
 const h=harness(()=>{throw Error('should not restore stale draft')},storage);h.render('one',book);
 assert.equal(h.render('one',book).chosen.id,'a');
});
test('controlled selection is the actual textbook used by stage two',()=>{
 const {useTextbookSelection}=loadMentionModule('useTextbookSelection',{react:{useState:init=>[init,()=>{}],useRef:init=>({current:init}),useEffect(){}},'../../lib/api':{api:{}}});
 assert.equal(useTextbookSelection(()=>{},null,book).chosen,book);
 assert.equal(useTextbookSelection(()=>{},book,null).chosen,null);
});
