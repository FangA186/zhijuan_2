import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const roots = [resolve('apps/web/src/lib'), resolve('apps/web/src/pages/conversation')];

function loadModule(name, overrides = {}, directory = roots[0]) {
  const seen = new Map();
  const load = file => {
    const path = ['.ts', '.tsx', ''].map(ext => file + ext).find(existsSync);
    if (seen.has(path)) return seen.get(path);
    const exported = {}; seen.set(path, exported);
    const code = ts.transpileModule(readFileSync(path, 'utf8'), { compilerOptions: {
      module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX,
    } }).outputText;
    new Function('require', 'exports', code)(dep => {
      if (dep in overrides) return overrides[dep];
      if (dep === 'react/jsx-runtime') return { jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }) };
      if (dep.startsWith('.')) return load(resolve(dirname(path), dep));
      throw Error('Unexpected dependency ' + dep);
    }, exported);
    return exported;
  };
  return load(resolve(directory, name));
}

function paper(overrides = {}) {
  return {
    mode: 'draft_first_v1',
    spec: { layout_preferences: { source: 'reference_major_layout_v1' } },
    content: { revision: 3, status: 'EDITABLE_DRAFT' },
    layout: { job: null },
    artifacts: [],
    ...overrides,
  };
}

function completedWordJob(mutate = {}) {
  return {
    job_id: 'job-word', status: 'COMPLETED', content_revision: 3, renderer_current: true,
    format: 'word', word_only: true,
    quality: { status: 'REVIEW', issues: [], checks_id: 'word_only', word_only: true },
    visual_review: { status: 'REVIEW', can_continue: false, applied_repair_rounds: 0, issues: [], content_revision: 3 },
    previews: [{ format: 'docx', url: '/preview/word.docx' }],
    ...mutate,
  };
}

function apiStub(initial, afterPrepare) {
  const calls = { prepare: [], rebuild: [] };
  const state = { paper: initial, prepared: false };
  return {
    calls,
    async getWorkbenchSession() { return { version: 11 }; },
    async getDraftPaper() {
      if (!state.prepared) return state.paper;
      return afterPrepare(state.paper);
    },
    async prepareDraftLayout(id, version, key, outputFormat) {
      calls.prepare.push({ id, version, key, outputFormat });
      state.prepared = true;
      return paper({ layout: { job: { job_id: 'job-word', status: 'RUNNING', content_revision: 3, previews: [] } } });
    },
    async rebuildDraftLayout(id, version, jobId, key, rebind, outputFormat) {
      calls.rebuild.push({ id, version, jobId, key, rebind, outputFormat });
      state.prepared = true;
      return paper({ layout: { job: { job_id: 'job-word', status: 'RUNNING', content_revision: 3, previews: [] } } });
    },
    async buildDraftArtifacts() { throw Error('artifact path must not run for Word source'); },
  };
}

test('word button admits a word-only layout job and downloads the docx preview', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const landing = paper({ layout: { job: completedWordJob() } });
  const api = apiStub(paper(), () => landing);
  const result = await referencePrintPreview(api, 'sid', 'docx', false, 'key-1', async () => {});
  assert.deepEqual(api.calls.prepare, [{ id: 'sid', version: 11, key: 'key-1', outputFormat: 'word' }]);
  assert.equal(result.file.kind, 'student_docx');
  assert.equal(result.file.download_url, '/preview/word.docx');
});

test('completed word-only preview is reused without a new job or model spend', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const api = apiStub(paper({ layout: { job: completedWordJob() } }));
  const result = await referencePrintPreview(api, 'sid', 'docx', false, 'key-2', async () => {});
  assert.equal(api.calls.prepare.length, 0);
  assert.equal(result.file.download_url, '/preview/word.docx');
});

test('old PASS-without-word_only job is not accepted as in-place Word', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const stale = completedWordJob({ quality: { status: 'PASS', issues: [] }, word_only: undefined, format: undefined });
  const api = apiStub(paper(), () => paper({ layout: { job: stale } }));
  await assert.rejects(referencePrintPreview(api, 'sid', 'docx', false, 'key-3', async () => {}),
    /未按原位换题生成/);
});

test('unsupported source fails with the backend reason and is never retried', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const failed = { job_id: 'job-word', status: 'FAILED', content_revision: 3, previews: [],
    error: '源卷结构暂不支持原位替换，未降级整卷重建：题号不一致' };
  const api = apiStub(paper(), () => paper({ layout: { job: failed } }));
  await assert.rejects(referencePrintPreview(api, 'sid', 'docx', false, 'key-4', async () => {}),
    /不支持原位替换/);
  assert.equal(api.calls.prepare.length, 1);
});

test('layout client sends output_format and never claims model authorization for Word', async () => {
  const requests = [];
  globalThis.fetch = async (url, options) => {
    requests.push({ url, body: JSON.parse(options.body), key: options.headers['Idempotency-Key'] });
    return { ok: true, json: async () => ({}) };
  };
  class FakeBase {
    workbenchUrl(path) { return path; }
    async responseJson(response) { return response.json(); }
  }
  const { ApiDraftPaper } = loadModule('apiDraftPaper', { './apiWorkbench': { ApiWorkbench: FakeBase } });
  const client = new ApiDraftPaper();
  await client.prepareDraftLayout('sid', 5, 'key-word', 'word');
  await client.prepareDraftLayout('sid', 5, 'key-pdf');
  await client.rebuildDraftLayout('sid', 5, 'job', 'key-rebuild', false, 'word');
  assert.deepEqual(requests[0].body, { target_version: 5, authorize_model: false, output_format: 'word' });
  assert.deepEqual(requests[1].body, { target_version: 5, authorize_model: true, output_format: 'word_pdf' });
  assert.equal(requests[2].body.output_format, 'word');
  assert.equal(requests[0].key, 'key-word');
});

test('stale renderer regenerates Word instead of returning old download', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const initial = paper({ layout: { job: completedWordJob({ renderer_current: false }) } });
  const next = paper({ layout: { job: completedWordJob({
    previews: [{ format: 'docx', url: '/preview/new.docx' }] }) } });
  const api = apiStub(initial, () => next);
  const result = await referencePrintPreview(api, 'sid', 'docx', false, 'fresh', async () => {});
  assert.equal(api.calls.prepare.length, 1);
  assert.equal(result.file.download_url, '/preview/new.docx');
});

test('late completion from old worker cannot be downloaded as current', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const api = apiStub(paper(), () => paper({ layout: {
    job: completedWordJob({ renderer_current: false }) } }));
  await assert.rejects(referencePrintPreview(api, 'sid', 'docx', false, 'late', async () => {}), /版本已过期/);
});

test('stale preview with unsafe source fails without returning old file', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const api = apiStub(paper({ layout: { job: completedWordJob({ renderer_current: false }) } }),
    () => paper({ layout: { job: completedWordJob({ status: 'FAILED', error: '未知保留区内容', previews: [] }) } }));
  await assert.rejects(referencePrintPreview(api, 'sid', 'docx', false, 'unsafe', async () => {}), /未知保留区/);
  assert.equal(api.calls.prepare.length, 1);
});
