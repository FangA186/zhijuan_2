import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const { requirementActivity } = loadMentionModule('requirementsActivityState');
const now=Date.parse('2026-10-30T10:05:00Z');
const base={ status:'RUNNING', progress:{phase:'reading',created_at:'2026-10-30T10:00:00Z',updated_at:'2026-10-30T10:04:50Z',observed_at:'2026-10-30T10:05:00Z',total_blocks:4,completed_blocks:2}};
test('active progress has spinner and honest phase, never claims generating paper',()=>{
 const s=requirementActivity(base,now);assert.equal(s.spinning,true);assert.equal(s.elapsed,300);assert.match(s.note,/尚未开始出题/);
 for(const phase of ['merging','repairing','reviewing'])assert.notEqual(requirementActivity({...base,progress:{...base.progress,phase}},now).title,s.title);
});
test('stale updates stop pretending progress, but do not manufacture a failure',()=>{
 const s=requirementActivity({...base,progress:{...base.progress,updated_at:'2026-10-30T10:00:00Z'}},now);
 assert.equal(s.spinning,false);assert.equal(s.warning,true);assert.equal(s.failed,false);assert.match(s.note,/不能据此判定失败/);
});
test('failed, paused, cancelled and reconciling states never keep the spinner',()=>{
 for(const status of ['FAILED','PAUSED','CANCELLED','RECONCILING','COMPLETED'])assert.equal(requirementActivity({...base,status},now).spinning,false);
 assert.equal(requirementActivity({...base,status:'FAILED'},now).failed,true);
});
test('polling failure and stale observed snapshot warn instead of endless loading',()=>{
 assert.equal(requirementActivity(base,now,true).title,'进度连接中断');
 assert.equal(requirementActivity(base,now+21000).spinning,false);
 assert.equal(requirementActivity({...base,status:'FAILED'},now,true).title,'需求理解失败');
});
