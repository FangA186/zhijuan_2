import test from 'node:test';
import assert from 'node:assert/strict';
import { deleteQuestion, deleteSection } from '../apps/web/src/lib/templateDocumentOperations.ts';

const block = (id, sourceId, text = `原文 ${sourceId}`) => ({ id, type: 'text', origin: 'source', text,
  source_ids: [sourceId], source_anchor: { asset_id: 'original', page: 1 } });
const question = (id, sourceId, materials = []) => ({ id, number_label: '', kind: 'short_answer', score_x100: 100,
  blocks: sourceId ? [block(`${id}-block`, sourceId)] : [], material_ids: materials, children: [], options: [] });
const document = (sections, source_handling, unresolved = []) => ({ schema_version: 2, template_id: 't1', source_kind: 'upload',
  document: { id: 'doc', title: 'Test', duration_minutes: null, total_score_x100: 300, blocks: [], source_ids: [] },
  sections, assets: [], unresolved, source_handling });

test('deleting one duplicate public reference updates the live node; last reference is explicitly excluded', () => {
  const before = document([{ id: 's1', title: '一', score_x100: 200, blocks: [], materials: [],
    questions: [question('q1', 'source-a'), question('q2', 'source-a')] }], [
    { source_id: 'source-a', disposition: 'document', node_id: 'q1', reason: null, teacher_acknowledged: false },
  ], [{ id: 'issue-q1', kind: 'field', field: 'kind', node_id: 'q1', reason: '检查题型', source_ids: ['source-a'] }]);
  const firstDelete = deleteQuestion(before, 'q1');
  assert.deepEqual(firstDelete.source_handling[0], { source_id: 'source-a', disposition: 'document', node_id: 'q2', reason: null, teacher_acknowledged: false });
  assert.equal(firstDelete.unresolved.length, 0);
  assert.deepEqual(firstDelete.sections[0].questions[0].blocks[0].source_ids, ['source-a']);
  const lastDelete = deleteQuestion(firstDelete, 'q2');
  assert.equal(lastDelete.source_handling[0].disposition, 'excluded');
  assert.equal(lastDelete.source_handling[0].teacher_acknowledged, true);
  assert.equal(lastDelete.source_handling[0].node_id, null);
  assert.deepEqual(before.sections[0].questions.map(item => item.id), ['q1', 'q2']);
});

test('deleting a question does not exclude a source still present in shared material', () => {
  const material = { id: 'm1', blocks: [block('mat-text', 'source-m')] };
  const before = document([{ id: 's1', title: '一', score_x100: 100, blocks: [], materials: [material],
    questions: [question('q1', null, ['m1'])] }], [
    { source_id: 'source-m', disposition: 'document', node_id: 'm1', reason: null, teacher_acknowledged: false },
  ]);
  const next = deleteQuestion(before, 'q1');
  assert.deepEqual(next.source_handling, before.source_handling);
  assert.equal(next.sections[0].materials[0].blocks[0].text, '原文 source-m');
});

test('deleting a section excludes only its unreferenced public sources and preserves private answers', () => {
  const before = document([
    { id: 's1', title: '一', score_x100: 200, blocks: [block('s1-block', 'source-section')], materials: [],
      questions: [question('q1', 'source-question'), question('q-answer', null)] },
    { id: 's2', title: '二', score_x100: 100, blocks: [], materials: [], questions: [question('q2', 'source-live')] },
  ], [
    { source_id: 'source-section', disposition: 'document', node_id: 's1', reason: null, teacher_acknowledged: false },
    { source_id: 'source-question', disposition: 'document', node_id: 'q1', reason: null, teacher_acknowledged: false },
    { source_id: 'source-live', disposition: 'document', node_id: 'q2', reason: null, teacher_acknowledged: false },
    { source_id: 'source-answer', disposition: 'answer', node_id: 'q-answer', reason: null, teacher_acknowledged: false },
  ]);
  const next = deleteSection(before, 's1');
  assert.deepEqual(next.source_handling.slice(0, 2).map(item => [item.disposition, item.teacher_acknowledged, item.node_id]), [
    ['excluded', true, null], ['excluded', true, null],
  ]);
  assert.deepEqual(next.source_handling[2], before.source_handling[2]);
  assert.deepEqual(next.source_handling[3], { ...before.source_handling[3], node_id: null });
  assert.equal(next.sections[0].questions[0].number_label, '1.');
  assert.deepEqual(before.sections[0].blocks[0].source_ids, ['source-section']);
});

test('unresolved source entries disappear only when every source is now explicitly excluded', () => {
  const before = document([{ id: 's1', title: '一', score_x100: 100, blocks: [], materials: [],
    questions: [question('q1', 'source-a')] }], [
    { source_id: 'source-a', disposition: 'document', node_id: 'q1', reason: null, teacher_acknowledged: false },
  ], [{ id: 'review-a', kind: 'unclassified_source', node_id: 'q1', reason: '待核对', source_ids: ['source-a'] }]);
  assert.equal(deleteQuestion(before, 'q1').unresolved.length, 0);
});
