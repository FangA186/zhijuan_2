import test from 'node:test';
import assert from 'node:assert/strict';
import { finalizeState } from '../apps/web/src/pages/conversation/finalizeState.ts';

const listening = { schema_version: 1, sections: [{ order: 1, genre: 'sentence',
  instruction: { speaker: 'NARRATOR', text: '读一遍' }, read_count: 1,
  items: [{ label: 'Number 1', turns: [{ speaker: 'FEMALE', text: 'Hi.' }] }] }] };
const paper = extra => ({ spec: {}, content: { revision: 1, title: 'x', nodes: [], completeness_issues: [], status: 'EDITABLE_DRAFT', ...extra },
  scoring: null, layout: {}, artifacts: [], confirmations: [], reviews: [], operations: [], content_history: [], mode: 'draft_first_v1' });

test('听力学案在定稿文件组里包含教师听力稿 Word/PDF', () => {
  const state = finalizeState(paper({ listening }), 'standard', true);
  assert.deepEqual(state.fileGroups.map(group => group.prefix),
    ['student', 'answer_sheet', 'teacher_answers', 'teacher_listening']);
  assert.ok(state.finalKinds.includes('teacher_listening_docx'));
  assert.ok(state.finalKinds.includes('teacher_listening_pdf'));
});

test('非听力卷不新增教师听力稿分组', () => {
  const state = finalizeState(paper({}), 'standard', true);
  assert.deepEqual(state.fileGroups.map(group => group.prefix),
    ['student', 'answer_sheet', 'teacher_answers']);
  assert.ok(!state.finalKinds.some(kind => kind.startsWith('teacher_listening')));
});

test('题卡合一仍保留听力稿分组且不含独立答题卡', () => {
  const combined = { ...paper({ listening }), spec: { paper_delivery: { mode: 'combined' } } };
  const state = finalizeState(combined, 'standard', true);
  assert.deepEqual(state.fileGroups.map(group => group.prefix),
    ['student', 'teacher_answers', 'teacher_listening']);
  assert.ok(state.finalKinds.includes('teacher_listening_docx'));
});
