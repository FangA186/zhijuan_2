import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness } from './frontend_setup_harness.mjs';

const region = { province_code: '440000', city_code: '441400', data_version: '2023' };
const model = {
  isChinese: true, isEnglish: false,
  spec: { material_id: 'book', region, taught_scope: { topics: [], scope_confirmed: true },
    chinese_config: { poetry_list: [], theme_prompt: '', writing_prompt: '' },
    confirmed_template: { source_kind: 'upload', template_id: 'tpl', template_version: 1, structure_version: 1, confirmation_id: 'confirmed', target_region: region },
    sections: [{ title: '古诗文与作文', question_type: 'essay' }] },
};
function footer(value) {
  return setupHarness('pages/foolproof-setup/wizard/WizardFooterActions.tsx', 'WizardFooterActions', {
    'lucide-react': { ArrowLeft: 'ArrowLeft', ArrowRight: 'ArrowRight' },
    '../../../lib/scoring': { calculateSectionsTotalX100() { return 10000; } },
    './regionalTemplateHelpers': { hasConfirmedTemplateContext(spec) { return Boolean(spec.confirmed_template); } },
  }, { model: value, currentStep: 2, onPrev() {}, onNext() {} });
}
test('Chinese poetry and essay preferences can both be empty after reference confirmation', () => {
  const h = footer(model);
  assert.equal(h.find(h.render(), 'button').props.disabled, undefined);
  const next = h.render().props.children.at(-1).props.children[0];
  assert.equal(next.props.disabled, false);
});
test('removing repeated footer copy does not bypass required reference confirmation', () => {
  const h = footer({ ...model, spec: { ...model.spec, confirmed_template: null } });
  const next = h.render().props.children.at(-1).props.children[0];
  assert.equal(next.props.disabled, true);
  assert.doesNotMatch(JSON.stringify(h.render()), /请先选择省市，上传并主动确认/);
});
