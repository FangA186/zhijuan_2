import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const {leafIds,checkboxState,toggleChapter}=loadMentionModule('chapterCheckboxes');
const tree=[{id:'u',title:'Unit',child_nodes:[{id:'x',title:'Sub',child_nodes:[{id:'a',title:'A'},{id:'b',title:'B'}]},{id:'c',title:'C'}]}];
test('select all then uncheck nested child leaves parent indeterminate',()=>{
 let selected=toggleChapter(tree,tree[0],[],true);assert.deepEqual(selected,['a','b','c']);
 selected=toggleChapter(tree,tree[0].child_nodes[0].child_nodes[0],selected,false);
 assert.deepEqual(selected,['b','c']);assert.equal(checkboxState(tree[0],selected),'partial');
 assert.equal(checkboxState(tree[0].child_nodes[0],selected),'partial');
});
test('partial subtree does not select siblings and clear is deterministic',()=>{
 const selected=toggleChapter(tree,tree[0].child_nodes[0],[],true);assert.deepEqual(selected,['a','b']);
 assert.equal(checkboxState(tree[0].child_nodes[1],selected),'none');
 assert.deepEqual(toggleChapter(tree,tree[0],selected,false),[]);assert.deepEqual(leafIds(tree),['a','b','c']);
});
