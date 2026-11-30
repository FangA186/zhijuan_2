import assert from 'node:assert/strict';
import test from 'node:test';
import {loadMentionModule} from './frontend_file_mentions_harness.mjs';
const {nextNodeSelection}=loadMentionModule('PaperNodeView');
test('single selection replaces and modifier selection toggles explicit node IDs',()=>{
 assert.deepEqual(nextNodeSelection(['q1'],'q2'),['q2']);
 assert.deepEqual(nextNodeSelection(['q1'],'q2',true),['q1','q2']);
 assert.deepEqual(nextNodeSelection(['q1','q2'],'q1',true),['q2']);
});
