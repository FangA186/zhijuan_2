import test from 'node:test';
import assert from 'node:assert/strict';
import { addQuestion, canMergeQuestions, canSplitQuestion, deleteQuestion, deleteSection, mergeQuestions, moveQuestion, moveSection, questionTotals, scoreAudit, splitQuestion, updateBlock } from '../apps/web/src/lib/templateDocumentOperations.ts';

const block = (id, text, source = []) => ({ id, type: 'text', origin: 'source', text, source_ids: source, source_anchor: { asset_id: 'asset-a', page: 1 } });
const question = (id, number, score, materials = [], children = []) => ({ id, number_label: number, kind: null, score_x100: score, blocks: [block(`${id}-text`, id)], material_ids: materials, children, options: [] });
const document = () => ({ schema_version: 2, template_id: 'template-1', source_kind: 'upload',
  document: { id: 'doc', title: 'Test', duration_minutes: null, total_score_x100: 600, blocks: [], source_ids: [] },
  sections: [
    { id: 's1', title: '一', score_x100: 300, blocks: [], materials: [{ id: 'm1', blocks: [block('mtext', '共享材料', ['source-m'])] }], questions: [question('q1', '1.', 100, ['m1']), question('q2', '2.', 200)] },
    { id: 's2', title: '二', score_x100: 300, blocks: [], materials: [], questions: [question('q3', '3.', 300)] },
  ], assets: [], unresolved: [], source_handling: [] });

test('cross-section move preserves question IDs and carries linked material content', () => {
  const next = moveQuestion(document(), 'q1', 's2');
  assert.equal(next.sections[0].questions.some(item => item.id === 'q1'), false);
  const moved = next.sections[1].questions.at(-1);
  assert.equal(moved.id, 'q1');
  const material = next.sections[1].materials.find(item => item.id === moved.material_ids[0]);
  assert.equal(material.blocks[0].text, '共享材料');
  assert.notEqual(material.id, 'm1');
  assert.notEqual(material.blocks[0].id, 'mtext');
  assert.deepEqual(material.blocks[0].source_anchor, { asset_id: 'asset-a', page: 1 });
  assert.deepEqual(material.blocks[0].source_ids, ['source-m']);
  const ids = next.sections.flatMap(section => [...section.blocks, ...section.materials.flatMap(item => item.blocks), ...section.questions.flatMap(item => item.blocks)].map(item => item.id));
  assert.equal(new Set(ids).size, ids.length);
});

test('moving a question to its current section does not move it to the end', () => {
  const before = document();
  assert.deepEqual(moveQuestion(before, 'q1', 's1'), before);
  assert.deepEqual(before.sections[0].questions.map(item => item.id), ['q1', 'q2']);
});

test('moving or deleting a section renumbers remaining questions in displayed order', () => {
  const before = document();
  const moved = moveSection(before, 's1', 1);
  assert.deepEqual(moved.sections.flatMap(section => section.questions.map(item => item.id)), ['q3', 'q1', 'q2']);
  assert.deepEqual(moved.sections.flatMap(section => section.questions.map(item => item.number_label)), ['1.', '2.', '3.']);
  const deleted = deleteSection(before, 's1');
  assert.deepEqual(deleted.sections.flatMap(section => section.questions.map(item => item.id)), ['q3']);
  assert.deepEqual(deleted.sections.flatMap(section => section.questions.map(item => item.number_label)), ['1.']);
  assert.deepEqual(deleteSection(before, 'missing'), before);
});

test('merge and split retain stable question IDs and score totals', () => {
  assert.equal(canMergeQuestions(document(), 's1', ['q1', 'q2']), true);
  const merged = mergeQuestions(document(), 's1', ['q1', 'q2']);
  const parent = merged.sections[0].questions[0];
  assert.deepEqual(parent.children.map(item => item.id), ['q1', 'q2']);
  assert.equal(questionTotals(merged).score_x100, 600);
  const split = splitQuestion(merged, parent.id);
  assert.deepEqual(split.sections[0].questions.map(item => item.id), ['q1', 'q2']);
  assert.equal(questionTotals(split).score_x100, 600);
});

test('splitting a material group preserves its instruction and parent material links', () => {
  const before = document();
  const sourceMaterial = before.sections[0].materials[0];
  before.sections[0].questions = [{ id: 'group', number_label: '1.', kind: 'material_group', score_x100: 300,
    blocks: [block('group-instruction', '共享题干', ['source-instruction'])], material_ids: [sourceMaterial.id],
    children: [question('child-a', '1.1', 100), question('child-b', '1.2', 200)], options: [] }];
  before.source_handling = [{ source_id: 'source-instruction', disposition: 'document', node_id: 'group' }];
  const next = splitQuestion(before, 'group');
  const section = next.sections[0];
  const promoted = section.materials.find(item => item.blocks.some(itemBlock => itemBlock.id === 'group-instruction'));
  assert.ok(promoted);
  assert.equal(promoted.blocks[0].text, '共享题干');
  assert.deepEqual(promoted.blocks[0].source_ids, ['source-instruction']);
  assert.deepEqual(promoted.blocks[0].source_anchor, { asset_id: 'asset-a', page: 1 });
  assert.deepEqual(next.source_handling[0], { source_id: 'source-instruction', disposition: 'document', node_id: promoted.id });
  assert.deepEqual(section.questions.map(item => item.material_ids), [['m1', promoted.id], ['m1', promoted.id]]);
  assert.deepEqual(section.questions.map(item => item.id), ['child-a', 'child-b']);
});

test('split blocks ambiguous group scores and options rather than dropping them', () => {
  const before = document();
  const group = { id: 'group', number_label: '1.', kind: 'material_group', score_x100: 500, blocks: [], material_ids: [],
    children: [question('child-a', '1.1', 100), question('child-b', '1.2', 100)], options: [] };
  before.sections[0].questions = [group];
  assert.equal(canSplitQuestion(before, 'group'), false);
  assert.deepEqual(splitQuestion(before, 'group'), before);
  before.sections[0].questions[0] = { ...group, score_x100: null, options: [{ id: 'option', label: 'A', blocks: [] }] };
  assert.equal(canSplitQuestion(before, 'group'), false);
  assert.deepEqual(splitQuestion(before, 'group'), before);
});

test('non-adjacent questions cannot be merged and reordered silently', () => {
  const before = document();
  before.sections[0].questions.push(question('q4', '4.', 100));
  assert.equal(canMergeQuestions(before, 's1', ['q1', 'q4']), false);
  assert.deepEqual(mergeQuestions(before, 's1', ['q1', 'q4']), before);
  assert.deepEqual(before.sections[0].questions.map(item => item.id), ['q1', 'q2', 'q4']);
});

test('null scores stay pending and block score confirmation; added question can be undone by deletion', () => {
  const withQuestion = addQuestion(document(), 's2');
  assert.equal(withQuestion.sections[1].questions.at(-1).blocks[0].source_anchor, null);
  assert.equal(questionTotals(withQuestion).unknownScores, 1);
  assert.equal(scoreAudit(withQuestion).matches, false);
  const addedId = withQuestion.sections[1].questions.at(-1).id;
  const removed = deleteQuestion(withQuestion, addedId);
  assert.equal(questionTotals(removed).unknownScores, 0);
  assert.equal(scoreAudit(removed).matches, true);
});

test('editing a block preserves its source link and anchor', () => {
  const before = document();
  const after = updateBlock(before, 'q1-text', { text: '修订题干' });
  const edited = after.sections[0].questions[0].blocks[0];
  assert.equal(edited.text, '修订题干');
  assert.deepEqual(edited.source_ids, []);
  assert.equal(edited.source_anchor.page, 1);
  assert.equal(before.sections[0].questions[0].blocks[0].text, 'q1');
});
