import test from 'node:test';
import assert from 'node:assert/strict';
import { confirmedTemplateSpec, sameTemplateCurriculum } from '../apps/web/src/pages/foolproof-setup/wizard/confirmedTemplateSpec.ts';

test('restore uses confirmed structure and keeps teacher scope instead of stale draft scores', () => {
  const spec = { sections: [{ id: 'old', topics: ['未选择'] }], taught_scope: { topics: ['已选范围'] },
    chinese_config: { poetry_list: ['《赤壁赋》苏轼'] }, total_score_x100: 10000, duration_minutes: 90 };
  const template = { structure: { total_score_x100: 1000, duration_minutes: 30, sections: [
    { id: 'new', title: '现代文', question_type: 'short_answer', count: 2, item_scores_x100: [400, 600] },
  ] } };
  const selection = { template_id: 'template', template_version: 2, structure_version: 2,
    confirmation_id: 'confirmed', target_region: {}, curriculum: { private_extra: true } };
  const result = confirmedTemplateSpec(spec, template, selection);
  assert.equal(result.total_score_x100, 1000);
  assert.equal(result.sections.length, 1);
  assert.deepEqual(result.sections[0].item_scores_x100, [400, 600]);
  assert.deepEqual(result.sections[0].topics, ['已选范围']);
  assert.deepEqual(result.chinese_config, spec.chinese_config);
  assert.deepEqual(result.taught_scope, spec.taught_scope);
  assert.equal(result.confirmed_template.curriculum, undefined);
  assert.equal(result.confirmed_template.template_version, 2);
});

test('a late template response cannot apply after textbook, grade, volume or purpose changes', () => {
  const spec = { material_id: 'book', subject_label: '语文', grade_label: '高一', module: '必修上册', purpose: 'review' };
  const template = { curriculum: { textbook_id: 'book', subject: '语文', grade: '高一', volume: '必修上册' }, purpose: 'review' };
  assert.equal(sameTemplateCurriculum(spec, template), true);
  for (const key of ['material_id', 'subject_label', 'grade_label', 'module', 'purpose']) {
    assert.equal(sameTemplateCurriculum({ ...spec, [key]: 'changed' }, template), false, key);
  }
});
