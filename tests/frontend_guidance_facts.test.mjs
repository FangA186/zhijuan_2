import assert from 'node:assert/strict';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const exports = loadMentionModule('guidanceFacts');
const { guidanceFacts, grades } = exports;
assert.equal(grades.length, 12);
const sourceOnly = guidanceFacts({ template_summary: { title: '三年级语文卷' } });
assert.equal(sourceOnly.grade_label, '');
assert.equal(sourceOnly.subject_label, '');
for (const key of ['textbook', 'module', 'scope', 'region', 'duration_minutes', 'total_score']) assert.equal(sourceOnly[key], '');
const withKnown = guidanceFacts({ template_summary: { title: '三年级语文卷' }, known_values: { grade_label: '高一',
  subject_label: '数学', total_score_x100: 12000, duration_minutes: 100, taught_scope: { topics: ['函数'] } } });
assert.equal(withKnown.grade_label, '');
assert.equal(withKnown.subject_label, '');
assert.equal(withKnown.total_score, '120');
assert.equal(withKnown.scope, '函数');
console.log('PASS explicit facts, all three stages, unknowns stay empty, confirmed overrides source');
