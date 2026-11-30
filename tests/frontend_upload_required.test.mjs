import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness, testStorage } from './frontend_setup_harness.mjs';
import * as helpers from '../apps/web/src/pages/foolproof-setup/wizard/regionalTemplateHelpers.ts';
import * as confirmed from '../apps/web/src/pages/foolproof-setup/wizard/confirmedTemplateSpec.ts';
import { canonicalTemplateReference, retainVerifiedTemplateSource } from '../apps/web/src/lib/templateReference.ts';

const region = { province_code: '310000', city_code: '310100', data_version: '2023' };
const spec = () => ({ material_id: 'book', subject_label: '英语', grade_label: '高一', module: '上册', purpose: 'review',
  region, sections: [], taught_scope: { topics: [], scope_confirmed: true } });
const reference = { template_id: 'tpl', template_version: 1, structure_version: 1, confirmation_id: 'confirmed', target_region: region };

function regionalHarness(kind, complete = true, options = {}) {
  const model = { spec: { ...spec(), confirmed_template: reference }, templateApplied: null,
    setSpec(update) { this.spec = typeof update === 'function' ? update(this.spec) : update; },
    setTemplateApplied(value) { this.templateApplied = value; }, setPreview() {} };
  const selection = { ...reference, template_id: options.selectionId || reference.template_id,
    curriculum: { textbook_id: 'book', subject: '英语', grade: '高一', volume: '上册' }, purpose: 'review' };
  const record = { ...selection, source_kind: kind, complete, structure: { sections: [], total_score_x100: 100 }, file_refs: [] };
  const calls = [];
  const templateIds = [];
  const api = { getRegions: async () => { calls.push('regions'); return { data_version: '2023', provinces: [
    { code: region.province_code, cities: [{ code: region.city_code }] }] }; },
    getCurrentTemplateSelection: async () => { calls.push('selection'); return selection; },
    getTemplate: async id => { calls.push('template'); templateIds.push(id); return options.records?.[id] || record; },
    getLatestTemplateParseJob: async id => { calls.push('latest-job'); return options.latestJob || null; } };
  const harness = setupHarness('pages/foolproof-setup/wizard/RegionalTemplatePanel.tsx', 'RegionalTemplatePanel', {
    '../../../lib/api': { api }, './regionalTemplateHelpers': helpers, './confirmedTemplateSpec': confirmed,
    './useTemplateSelectionRecovery': { __module: 'pages/foolproof-setup/wizard/useTemplateSelectionRecovery.ts', dependencies: {
      '../../../lib/api': { api }, './confirmedTemplateSpec': confirmed, './regionalTemplateHelpers': helpers,
    } },
    './TemplateDocumentEditor': { TemplateDocumentEditor: 'TemplateDocumentEditor' },
    './TemplateRecordSummary': { TemplateRecordSummary: 'TemplateRecordSummary' },
  }, { model });
  return { ...harness, model, calls, templateIds };
}

test('region and a confirmed source upload are required; searched or unknown metadata is rejected', () => {
  assert.equal(helpers.hasConfirmedTemplateContext({ ...spec(), confirmed_template: { ...reference, source_kind: 'upload' } }), true);
  for (const source_kind of ['search', undefined]) {
    assert.equal(helpers.hasConfirmedTemplateContext({ ...spec(), confirmed_template: { ...reference, source_kind } }), false);
  }
  assert.equal(helpers.hasConfirmedTemplateContext({ ...spec(), region: { ...region, city_code: '' },
    confirmed_template: { ...reference, source_kind: 'upload' } }), false);
});

test('mount with old pending search storage makes no search request or poll and restores existing confirmed upload', async t => {
  const storage = testStorage(t);
  storage.set('zhijuan_template_search_job_id', 'old-search'); storage.set('zhijuan_template_search_pending', '{}');
  const panel = regionalHarness('upload');
  await panel.settle();
  assert.deepEqual(panel.calls.sort(), ['latest-job', 'regions', 'selection', 'template']);
  assert.equal(panel.model.templateApplied.source, 'uploaded');
  assert.equal(panel.model.spec.confirmed_template.source_kind, 'upload');
  assert.equal(panel.find(panel.render(), 'TemplateSearchPanel'), null);
});

test('historical searched confirmation cannot become uploaded even when old browser source label says uploaded', async t => {
  const storage = testStorage(t); storage.set(helpers.SOURCE_KEY, 'uploaded');
  const panel = regionalHarness('search');
  await panel.settle();
  assert.equal(panel.model.spec.confirmed_template, null);
  assert.equal(panel.model.templateApplied, null);
  assert.equal(panel.find(panel.render(), 'TemplateDetails'), null);
});

test('new upload replaces the local selection only after a new active confirmation', async t => {
  const storage = testStorage(t);
  const panel = regionalHarness('upload'); await panel.settle();
  panel.find(panel.render(), 'TemplateUploadPanel').props.onParseStarted({ source_kind: 'upload', template_id: 'new-template', parse_job_id: 'parse-job', status: 'QUEUED', draft_version: 0 });
  assert.equal(panel.model.spec.confirmed_template, null);
  assert.equal(panel.model.templateApplied, null);
  assert.equal(storage.get(helpers.UPLOAD_KEY), 'new-template');
});

test('a newer local upload is not replaced by an older server selection and its live parse job resumes', async t => {
  testStorage(t).set(helpers.UPLOAD_KEY, 'new-upload');
  const current = { template_id: 'new-upload', source_kind: 'upload', target_region: region, curriculum: {}, purpose: 'review', complete: false,
    structure: { title: '最近上传', sections: [], total_score_x100: null }, file_refs: [], review_items: [] };
  const panel = regionalHarness('upload', true, { selectionId: 'old-template', records: { 'new-upload': current }, latestJob: {
    job_id: 'real-latest-job', template_id: 'new-upload', status: 'RECONCILING', version: 2,
  } });
  await panel.settle();
  assert.deepEqual(panel.templateIds, ['new-upload']);
  assert.equal(panel.model.spec.confirmed_template, null);
  const editor = panel.find(panel.render(), 'TemplateDocumentEditor');
  assert.equal(editor.props.templateId, 'new-upload');
  assert.equal(editor.props.parseJobId, 'real-latest-job');
});

test('failed latest parse job opens its existing draft while reparse remains a separate action', async t => {
  testStorage(t);
  const panel = regionalHarness('upload', true, { latestJob: {
    job_id: 'failed-job', template_id: 'tpl', status: 'FAILED', version: 1, error: 'source parse failed',
  } });
  await panel.settle();
  const summary = panel.find(panel.render(), 'TemplateRecordSummary');
  summary.props.onOpen();
  const editor = panel.find(panel.render(), 'TemplateDocumentEditor');
  assert.equal(editor.props.templateId, 'tpl');
  assert.equal(editor.props.parseJobId, 'failed-job');
});

test('failed summary exposes independent open-draft and active-reparse actions', () => {
  const actions = [];
  const summary = setupHarness('pages/foolproof-setup/wizard/TemplateRecordSummary.tsx', 'TemplateRecordSummary', {}, {
    template: { template_id: 'tpl', structure: { title: '试卷', sections: [] }, file_refs: [], complete: false, review_items: [], parse_status: 'FAILED' },
    latestParseJob: { job_id: 'failed-job', template_id: 'tpl', status: 'FAILED', version: 1, error: '解析失败' },
    confirmed: false, canUse: true, hasDraft: true, busy: false, unknown: false,
    onOpen: () => actions.push('open'), onReparse: () => actions.push('reparse'),
  });
  const buttons = [];
  const visit = node => {
    if (Array.isArray(node)) { node.forEach(visit); return; }
    if (!node || typeof node !== 'object') return;
    if (node.type === 'button') buttons.push(node);
    for (const child of node.props?.children || []) visit(child);
  };
  visit(summary.render());
  assert.equal(buttons.length, 2);
  assert.match(JSON.stringify(buttons[0]), /查看原件与已有草稿/);
  assert.match(JSON.stringify(buttons[1]), /主动重新解析/);
  buttons[0].props.onClick(); buttons[1].props.onClick();
  assert.deepEqual(actions, ['open', 'reparse']);
});

test('only an unchanged reference retains verified upload UI metadata, which is always stripped on wire', () => {
  const previous = { ...reference, source_kind: 'upload' };
  assert.equal(retainVerifiedTemplateSource(reference, previous).source_kind, 'upload');
  assert.equal(retainVerifiedTemplateSource({ ...reference,
    target_region: { data_version: '2023', city_code: '310100', province_code: '310000' } }, previous).source_kind, 'upload');
  assert.equal(retainVerifiedTemplateSource({ ...reference, confirmation_id: 'changed' }, previous).source_kind, undefined);
  assert.equal(retainVerifiedTemplateSource(reference, { ...reference, source_kind: 'search' }).source_kind, undefined);
  assert.equal(canonicalTemplateReference(previous).source_kind, undefined);
});
