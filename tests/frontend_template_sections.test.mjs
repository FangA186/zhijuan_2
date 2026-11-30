import test from 'node:test';
import assert from 'node:assert/strict';
import { hasSectionBindings, paperSectionGroups } from '../apps/web/src/pages/exam-paper/paperSections.ts';
import { answerForQuestion, getSafeAnswerText, validationCheckId } from '../apps/web/src/components/exportSupport.ts';
import { answerScoring } from '../apps/web/src/lib/answerScoring.ts';

const question = (local_id, kind, section_id, order, score_x100, children = []) => ({
  public: { local_id, kind, section_id, section_order: section_id === 'reading' ? 1 : 2, order, score_x100, children },
  private: { answers: [] },
});

test('paper view keeps confirmed big-question order and totals shared-material leaf questions', () => {
  const material = question('mg_reading', 'material_group', 'reading', 1, 0, [
    { local_id: 'read_a', kind: 'short_answer', order: 1, score_x100: 300, children: [] },
    { local_id: 'read_b', kind: 'fill_blank', order: 2, score_x100: 400, children: [] },
  ]);
  const choice = question('choice_1', 'single_choice', 'choice', 3, 200);
  const groups = paperSectionGroups([
    { id: 'reading', title: '一、材料阅读', question_type: 'material_group', count: 1, score_each_x100: 0, topics: [] },
    { id: 'choice', title: '二、选择题', question_type: 'single_choice', count: 1, score_each_x100: 200, topics: [] },
  ], [choice, material]);

  assert.equal(hasSectionBindings([choice, material]), true);
  assert.deepEqual(groups.map(group => group.id), ['reading', 'choice']);
  assert.deepEqual(groups[0].candidates.map(candidate => candidate.public.local_id), ['mg_reading']);
  assert.equal(groups[0].question_count, 2);
  assert.equal(groups[0].score_x100, 700);
  assert.equal(groups[1].question_count, 1);
  assert.equal(groups[1].score_x100, 200);
});

test('teacher preview binds canonical answers and distinct rubrics to each child without fallback', () => {
  const questionA = { local_id: 'read_a', options: [] };
  const questionB = { local_id: 'read_b', options: [] };
  const candidate = { public: { local_id: 'mg_reading', options: [], children: [questionA, questionB] }, private: { answers: [
    { local_question_id: 'read_a', accepted_answers: [{ value: '北方', format: 'text', conditions: '' }],
      solution: [{ type: 'text', text: '第一题解析' }], rubric: [{ id: 'a', description: '辨认方位', score_x100: 300 }] },
    { local_question_id: 'read_b', accepted_answers: [{ value: '东方', format: 'text', conditions: '' }],
      solution: [{ type: 'text', text: '第二题解析' }], rubric: [{ id: 'b', description: '分析变化', score_x100: 400 }] },
  ] } };

  const first = answerForQuestion(candidate, questionA.local_id);
  const second = answerForQuestion(candidate, questionB.local_id);
  assert.equal(getSafeAnswerText(first, { public: questionA }), '北方');
  assert.equal(getSafeAnswerText(second, { public: questionB }), '东方');
  assert.notEqual(first.rubric[0].description, second.rubric[0].description);
  assert.equal(answerScoring({ kind: 'short_answer', score_x100: 300 }, first).rows[0].description, '辨认方位');
  assert.equal(answerScoring({ kind: 'short_answer', score_x100: 400 }, second).rows[0].description, '分析变化');
  assert.equal(answerForQuestion(candidate, 'missing-child'), undefined);
  assert.equal(validationCheckId('read_a', 'mg_reading'), 'mg_reading');
  assert.equal(validationCheckId('standalone'), 'standalone');
  assert.equal(getSafeAnswerText({ local_question_id: 'essay', accepted_answers: [],
    solution: [{ type: 'text', text: '教师范文内容' }] }, { public: { options: [] } }), '教师范文内容');
  const conflicting = { private: { answers: [
    { target_local_id: 'read_a', accepted_answers: [{ value: 'legacy' }] },
    { local_question_id: 'read_a', accepted_answers: [{ value: 'canonical' }] },
  ] } };
  assert.equal(getSafeAnswerText(answerForQuestion(conflicting, 'read_a'), { public: questionA }), 'canonical');
});

test('actual section scores remain distinct from the planned paper total', () => {
  const actual = paperSectionGroups([
    { id: 'reading', title: '现代文阅读', question_type: 'material_group', count: 1, score_each_x100: 0, topics: [] },
    { id: 'essay', title: '作文', question_type: 'essay', count: 1, score_each_x100: 600, topics: [] },
  ], [question('mg_reading', 'material_group', 'reading', 1, 0, [
    { local_id: 'read_a', kind: 'short_answer', order: 1, score_x100: 300, children: [] },
    { local_id: 'read_b', kind: 'short_answer', order: 2, score_x100: 400, children: [] },
  ]), question('essay_1', 'essay', 'essay', 2, 600)]);
  const currentTotal = actual.reduce((sum, group) => sum + group.score_x100, 0);
  const plannedTotal = 1600;
  assert.equal(currentTotal, 1300);
  assert.equal(plannedTotal, 1600);
  assert.notEqual(currentTotal, plannedTotal, 'the actual 13-point subtotal must not be shown as the 16-point plan');
  assert.equal(actual[1].title, '作文');
});
