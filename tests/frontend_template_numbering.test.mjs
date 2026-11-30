import test from 'node:test';
import assert from 'node:assert/strict';
import { addQuestion, deleteQuestion, deleteSection, mergeQuestions, moveQuestion, moveQuestionOrder, moveSection, questionTotals, splitQuestion } from '../apps/web/src/lib/templateDocumentOperations.ts';

const block = (id, text) => ({ id, type: 'text', origin: 'source', text, source_ids: ['source-1'], source_anchor: { asset_id: 'original', page: 1 } });
const question = (id, label, score = 100, children = []) => ({ id, number_label: label,
  kind: children.length ? 'material_group' : 'short_answer', score_x100: score,
  blocks: [block(`${id}-block`, `印刷字样 ${label}`)], material_ids: [], children, options: [] });

function hierarchicalDocument() {
  const firstNine = Array.from({ length: 9 }, (_, index) => question(`top-${index + 1}`, `${index + 1}.`));
  const grandchildren = [question('q10a-1', '(1)'), question('q10a-2', '(2)')];
  const children10 = [question('q10a', '(1)', 100, grandchildren), question('q10b', '(2)'), question('q10c', '(3)')];
  const children11 = [question('q11a', '(1)'), question('q11b', '(2)')];
  return { schema_version: 2, template_id: 't-number', source_kind: 'upload',
    document: { id: 'doc', title: '编号合成卷', duration_minutes: null, total_score_x100: 2500, blocks: [], source_ids: [] },
    sections: [
      { id: 's1', title: '前九题与第十题', score_x100: 2000, blocks: [], materials: [],
        questions: [...firstNine, question('q10', '10.', 400, children10)] },
      { id: 's2', title: '第十一题及以后', score_x100: 500, blocks: [], materials: [],
        questions: [question('q11', '11.', 200, children11)] },
    ], assets: [], unresolved: [], source_handling: [] };
}

test('renumbering keeps top-level sequence independent from per-parent child numbers', () => {
  const before = hierarchicalDocument();
  const sourceText = before.sections[0].questions.at(-1).blocks[0].text;
  const updated = addQuestion(before, 's2');
  const top = updated.sections.flatMap(section => section.questions);
  assert.equal(top[9].id, 'q10');
  assert.equal(top[9].number_label, '10.');
  assert.equal(top[10].id, 'q11');
  assert.equal(top[10].number_label, '11.');
  assert.equal(top[11].number_label, '12.');
  assert.deepEqual(top[9].children.map(item => item.number_label), ['(1)', '(2)', '(3)']);
  assert.deepEqual(top[9].children[0].children.map(item => item.number_label), ['(1)(1)', '(1)(2)']);
  assert.deepEqual(top[10].children.map(item => item.number_label), ['(1)', '(2)']);
  assert.equal(top[9].blocks[0].text, sourceText);
  assert.deepEqual(top[9].blocks[0].source_ids, ['source-1']);
  assert.deepEqual(top[9].blocks[0].source_anchor, { asset_id: 'original', page: 1 });
  assert.deepEqual(top.slice(0, 11).map(item => item.id), [...Array.from({ length: 9 }, (_, i) => `top-${i + 1}`), 'q10', 'q11']);
});

test('move, delete, split, and merge preserve local numbering scopes and stable IDs', () => {
  let doc = hierarchicalDocument();
  doc = moveSection(doc, 's2', -1);
  assert.equal(doc.sections[0].questions[0].number_label, '1.');
  assert.deepEqual(doc.sections[0].questions[0].children.map(item => item.number_label), ['(1)', '(2)']);
  doc = deleteQuestion(doc, 'q10');
  assert.equal(doc.sections[0].questions[0].id, 'q11');
  assert.equal(doc.sections[0].questions[0].number_label, '1.');
  doc = splitQuestion(doc, 'q11');
  assert.deepEqual(doc.sections[0].questions.slice(0, 2).map(item => [item.id, item.number_label]), [['q11a', '1.'], ['q11b', '2.']]);
  doc = mergeQuestions(doc, 's2', ['q11a', 'q11b']);
  const merged = doc.sections[0].questions[0];
  assert.equal(merged.kind, 'material_group');
  assert.deepEqual(merged.children.map(item => [item.id, item.number_label]), [['q11a', '(1)'], ['q11b', '(2)']]);
  assert.equal(questionTotals(doc).count, 11);
});

test('moving nested roots and deleting their section never consume top-level numbers', () => {
  const before = hierarchicalDocument();
  const movedSection = moveSection(before, 's2', -1);
  assert.deepEqual(movedSection.sections.flatMap(section => section.questions.map(item => item.number_label)),
    ['1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.', '10.', '11.']);
  assert.deepEqual(movedSection.sections[0].questions[0].children.map(item => item.number_label), ['(1)', '(2)']);
  const movedQuestion = moveQuestion(before, 'q10', 's2');
  const secondRoots = movedQuestion.sections[1].questions;
  assert.deepEqual(secondRoots.map(item => [item.id, item.number_label]), [['q11', '10.'], ['q10', '11.']]);
  assert.deepEqual(secondRoots[1].children.map(item => item.number_label), ['(1)', '(2)', '(3)']);
  const reordered = moveQuestionOrder(before, 'q10', -1);
  assert.deepEqual(reordered.sections[0].questions.slice(-2).map(item => [item.id, item.number_label]), [['q10', '9.'], ['top-9', '10.']]);
  assert.deepEqual(reordered.sections[0].questions.at(-2).children.map(item => item.number_label), ['(1)', '(2)', '(3)']);
  const deleted = deleteSection(before, 's1');
  assert.equal(deleted.sections[0].questions[0].number_label, '1.');
  assert.deepEqual(deleted.sections[0].questions[0].children.map(item => item.number_label), ['(1)', '(2)']);
});
