import test from 'node:test';
import assert from 'node:assert/strict';
import { build } from '../apps/web/node_modules/esbuild/lib/main.js';
import { setupHarness, testStorage } from './frontend_setup_harness.mjs';
import * as regional from '../apps/web/src/pages/foolproof-setup/wizard/regionalTemplateHelpers.ts';

const spec = () => ({ title: '测试', stage: 'junior', stage_year: 1, subject_code: 'english', subject_label: '英语',
  grade_label: '七年级', module: '上册', total_score_x100: 100, sections: [],
  taught_scope: { topics: [], excluded_topics: [], permitted_methods: [], scope_confirmed: true },
  region: { province_code: '310000', city_code: '310100', data_version: '2023' },
  confirmed_template: { source_kind: 'upload', template_id: 'tpl', template_version: 1, structure_version: 1,
    confirmation_id: 'confirmed', target_region: { province_code: '310000', city_code: '310100', data_version: '2023' } } });

function generationModel(value) {
  const calls = []; const state = { spec: value, readiness: { versionConfirmed: true, ready: true },
    readinessChecking: false, isSubmitting: false, hasActiveJob: false, startInFlight: { current: false },
    preview: {}, previewSpec: JSON.stringify(value), setScopeNotice: value => calls.push(value) };
  const dependencies = { './usePlanner': { usePlanner: () => ({ planningBusy: false }) },
    '../../lib/topicPlanning': { repairTemplateTopicScope: () => null }, '../../lib/api': { api: {
      saveExamSpec: () => { calls.push('save'); }, confirmBlueprint: () => { calls.push('confirm'); },
      startGenerationJob: () => { calls.push('start'); } } }, '../../lib/runtimeReasons': { reasonLabel: value => value },
    '../../lib/sectionScope': { sectionIssues: () => [] }, '../../lib/scoring': { formatScoreX100: () => '1' },
    './foolproofSetupPresets': { PRESET_DEFINITIONS: [] }, './wizard/regionalTemplateHelpers': regional };
  const harness = setupHarness('pages/foolproof-setup/useFoolproofSetupGeneration.ts', 'useFoolproofSetupGeneration',
    dependencies, state);
  return { calls, state, harness, dependencies };
}

test('searched templates and overlong prompts cannot save for planning or directly start even with a matching old preview', async () => {
  for (const value of [{ ...spec(), confirmed_template: { ...spec().confirmed_template, source_kind: 'search' } },
    { ...spec(), additional_prompt: 'x'.repeat(4001) }]) {
    const model = generationModel(value); const actions = model.harness.render();
    assert.equal(actions.canPlan, false); assert.equal(actions.canStart, false);
    await actions.handleOneClickGenerate(); await actions.handleConfirmAndStart();
    assert.equal(model.calls.includes('save'), false);
    assert.equal(model.calls.includes('confirm'), false); assert.equal(model.calls.includes('start'), false);
  }
});

test('changing the optional prompt makes a previously matching blueprint stale', () => {
  const model = generationModel(spec());
  model.state.spec = { ...model.state.spec, additional_prompt: 'new prompt' };
  const actions = model.harness.render();
  assert.equal(actions.canPlan, true); assert.equal(actions.canStart, false);
});

test('optional prompt edits retain scope and invalidate the visible plan with a native 4000 limit', () => {
  const model = { spec: spec(), preview: {}, setPreview(value) { this.preview = value; },
    setSpec(update) { this.spec = typeof update === 'function' ? update(this.spec) : update; } };
  const priorScope = model.spec.taught_scope;
  const panel = setupHarness('pages/foolproof-setup/wizard/AdditionalPromptPanel.tsx', 'AdditionalPromptPanel', {}, { model });
  const textarea = panel.find(panel.render(), 'textarea');
  assert.equal(textarea.props.maxLength, 4000); assert.equal(textarea.props.value, '');
  textarea.props.onChange({ target: { value: '强调生活场景' } });
  assert.equal(model.spec.additional_prompt, '强调生活场景');
  assert.equal(model.spec.taught_scope, priorScope); assert.equal(model.preview, null);
});

test('the existing local draft path restores additional_prompt across reload without a save button', async t => {
  testStorage(t);
  const previousWindow = Object.getOwnPropertyDescriptor(globalThis, 'window');
  Object.defineProperty(globalThis, 'window', { configurable: true, value: { setInterval: () => 1 } });
  t.after(() => previousWindow ? Object.defineProperty(globalThis, 'window', previousWindow) : delete globalThis.window);
  const api = { getExamSpec: async () => spec(), fetchGenerationReadiness: async () => ({ ready: true }), getCurrentJob: async () => null };
  const dependencies = { '../../lib/api': { api }, '../../lib/stageYear': { subjectCodeFromLabel: () => 'english' } };
  const first = setupHarness('pages/foolproof-setup/useFoolproofSetupBase.ts', 'useFoolproofSetupBase', dependencies);
  const state = await first.settle();
  state.setSpec({ ...state.spec, additional_prompt: '保留此草稿提示词' });
  const reloaded = setupHarness('pages/foolproof-setup/useFoolproofSetupBase.ts', 'useFoolproofSetupBase', dependencies);
  assert.equal((await reloaded.settle()).spec.additional_prompt, '保留此草稿提示词');
});

test('planning save serializes the optional prompt and returned spec retains only matching upload UI metadata', async t => {
  testStorage(t);
  const built = await build({ entryPoints: ['apps/web/src/lib/apiBase.ts'], bundle: true, write: false,
    format: 'esm', platform: 'node', define: { 'import.meta.env': '{}' }, logLevel: 'silent' });
  const { ApiBase } = await import('data:text/javascript;base64,' + Buffer.from(built.outputFiles[0].text).toString('base64'));
  let stored = { ...spec(), confirmed_template: { ...spec().confirmed_template, source_kind: undefined } };
  let body;
  t.mock.method(globalThis, 'fetch', async (_url, options) => {
    if (options?.method === 'PUT') { body = JSON.parse(options.body); stored = body; }
    return new Response(JSON.stringify(stored), { headers: { ETag: '"2"' } });
  });
  const api = new ApiBase();
  const saved = await api.saveExamSpec({ ...spec(), additional_prompt: '  场景提示  ' });
  assert.equal(body.additional_prompt, '场景提示');
  assert.equal(body.confirmed_template.source_kind, undefined);
  assert.equal(saved.confirmed_template.source_kind, 'upload');
  assert.equal((await api.getExamSpec()).additional_prompt, '场景提示');
});
