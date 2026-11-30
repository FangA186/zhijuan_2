import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
import { setupHarness } from './frontend_setup_harness.mjs';

function apiClass() {
  const source = readFileSync(new URL('../apps/web/src/lib/apiRegionalTemplates.ts', import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  class Base { constructor() { this.baseUrl = 'http://api.test/v1'; } async responseJson(response) { return response.json(); } }
  const exports = {};
  new Function('require', 'exports', code)(name => name === './apiExamFiles' ? { ApiExamFiles: Base } : {}, exports);
  return exports.ApiRegionalTemplates;
}

function findButton(node, label) {
  if (!node || typeof node !== 'object') return null;
  if (node.type === 'button' && JSON.stringify(node.props.children).includes(label)) return node;
  for (const child of (node.props?.children || []).flat(Infinity)) {
    const found = findButton(child, label); if (found) return found;
  }
  return null;
}

test('reconcile API checks the existing native job with POST and no payload', async t => {
  const calls = [];
  t.mock.method(globalThis, 'fetch', async (url, options = {}) => {
    calls.push([url, options]);
    return { ok: true, json: async () => ({ job_id: 'job/one', status: 'RECONCILING', version: 4 }) };
  });
  const Api = apiClass();
  const job = await new Api().reconcileTemplateParseJob('job/one');
  assert.deepEqual(calls, [['http://api.test/v1/exams/template-parse/jobs/job%2Fone/reconcile', { method: 'POST' }]]);
  assert.deepEqual(job, { job_id: 'job/one', status: 'RECONCILING', version: 4 });
});

test('teacher reconcile action shows busy state and applies completed result without reparsing', async t => {
  const priorWindow = Object.getOwnPropertyDescriptor(globalThis, 'window');
  Object.defineProperty(globalThis, 'window', { configurable: true, value: {
    document: { body: {} }, setTimeout: () => 1, clearTimeout() {}, addEventListener() {}, removeEventListener() {},
  } });
  t.after(() => priorWindow ? Object.defineProperty(globalThis, 'window', priorWindow) : delete globalThis.window);
  let finishReconcile; let loaded = 0; let parsed = 0; let reparsed = 0;
  const finalJob = { job_id: 'job-1', template_id: 't1', status: 'COMPLETED', version: 5, output_draft_version: 2 };
  const api = {
    getTemplateParseJob: async () => ({ job_id: 'job-1', template_id: 't1', status: 'RECONCILING', version: 4 }),
    reconcileTemplateParseJob: () => new Promise(resolve => { finishReconcile = resolve; }),
    getTemplate: async () => ({ template_id: 't1' }), reparseTemplate: async () => { reparsed++; },
  };
  const draft = { loading: false, saving: false, conflict: false, saved: true, document: null, draftVersion: 1,
    canUndo: false, canRedo: false, assetUrls: {}, assetDetails: {}, restoreAvailable: false,
    load: async () => { loaded++; }, save: async () => null, change() {}, undo() {}, redo() {}, restore() {}, setConflict() {} };
  const harness = setupHarness('pages/foolproof-setup/wizard/TemplateDocumentEditor.tsx', 'TemplateDocumentEditor', {
    '../../../lib/templateParseDisplay': { __module: 'lib/templateParseDisplay.ts', dependencies: {} },
    '../../../lib/api': { api }, '../../../lib/templateDocumentOperations': { scoreAudit: () => ({ matches: false }) },
    './TemplateEditorHeader': { TemplateEditorHeader: () => null }, './TemplateEditorBody': { TemplateEditorBody: () => null },
    './useTemplateDraft': { useTemplateDraft: () => draft }, 'react-dom': { createPortal: children => children },
    './TemplateParseProgress': {
      __module: 'pages/foolproof-setup/wizard/TemplateParseProgress.tsx',
      dependencies: { '../../../lib/templateParseDisplay': { __module: 'lib/templateParseDisplay.ts', dependencies: {} } },
    },
  }, { templateId: 't1', parseJobId: 'job-1', canUse: false, targetRegion: null, curriculum: {}, purpose: 'practice',
    onClose() {}, onParsed() { parsed++; }, onConfirmed() {} });

  await harness.settle();
  const action = findButton(harness.render(), '核对解析状态');
  assert.ok(action, 'RECONCILING job exposes an explicit reconcile action');
  action.props.onClick();
  await Promise.resolve();
  const busy = findButton(harness.render(), '正在核对解析状态');
  assert.ok(busy?.props.disabled, 'button is disabled while the native GET reconciliation is pending');
  finishReconcile(finalJob);
  for (let index = 0; index < 12; index++) await Promise.resolve();
  assert.equal(loaded, 1);
  assert.equal(parsed, 1);
  assert.equal(reparsed, 0);
});

test('completed late proposal remains explicit and does not replace the draft', async t => {
  const priorWindow = Object.getOwnPropertyDescriptor(globalThis, 'window');
  Object.defineProperty(globalThis, 'window', { configurable: true, value: {
    document: { body: {} }, setTimeout: () => 1, clearTimeout() {}, addEventListener() {}, removeEventListener() {}, confirm: () => true,
  } });
  t.after(() => priorWindow ? Object.defineProperty(globalThis, 'window', priorWindow) : delete globalThis.window);
  let finishReconcile; let loaded = 0; let parsed = 0; let adopted = 0;
  const api = {
    getTemplateParseJob: async () => ({ job_id: 'job-2', template_id: 't2', status: 'RECONCILING', version: 1 }),
    reconcileTemplateParseJob: () => new Promise(resolve => { finishReconcile = resolve; }),
    getTemplate: async () => ({ template_id: 't2' }), adoptTemplateParseProposal: async () => { adopted++; },
  };
  const draft = { loading: false, saving: false, conflict: false, saved: true, document: null, draftVersion: 1,
    canUndo: false, canRedo: false, assetUrls: {}, assetDetails: {}, restoreAvailable: false,
    load: async () => { loaded++; }, save: async () => null, change() {}, undo() {}, redo() {}, restore() {}, setConflict() {} };
  const harness = setupHarness('pages/foolproof-setup/wizard/TemplateDocumentEditor.tsx', 'TemplateDocumentEditor', {
    '../../../lib/templateParseDisplay': { __module: 'lib/templateParseDisplay.ts', dependencies: {} },
    '../../../lib/api': { api }, '../../../lib/templateDocumentOperations': { scoreAudit: () => ({ matches: false }) },
    './TemplateEditorHeader': { TemplateEditorHeader: () => null }, './TemplateEditorBody': { TemplateEditorBody: () => null },
    './useTemplateDraft': { useTemplateDraft: () => draft }, 'react-dom': { createPortal: children => children },
    './TemplateParseProgress': {
      __module: 'pages/foolproof-setup/wizard/TemplateParseProgress.tsx',
      dependencies: { '../../../lib/templateParseDisplay': { __module: 'lib/templateParseDisplay.ts', dependencies: {} } },
    },
  }, { templateId: 't2', parseJobId: 'job-2', canUse: false, targetRegion: null, curriculum: {}, purpose: 'practice',
    onClose() {}, onParsed() { parsed++; }, onConfirmed() {} });

  await harness.settle();
  findButton(harness.render(), '核对解析状态').props.onClick();
  await Promise.resolve();
  finishReconcile({ job_id: 'job-2', template_id: 't2', status: 'COMPLETED', version: 2, proposal_available: true });
  for (let index = 0; index < 12; index++) await Promise.resolve();
  const tree = harness.render();
  assert.ok(findButton(tree, '以解析结果替换当前草稿'));
  assert.equal(loaded, 0);
  assert.equal(parsed, 0);
  assert.equal(adopted, 0);
});
