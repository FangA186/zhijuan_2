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

function wordJob(headerRevision) {
  return { job_id: 'job-old', status: 'COMPLETED', content_revision: 3, renderer_current: true,
    format: 'word', word_only: true, header_revision: headerRevision,
    quality: { status: 'REVIEW', issues: [], checks_id: 'word_only', word_only: true },
    visual_review: { status: 'REVIEW', can_continue: false, applied_repair_rounds: 0, issues: [], content_revision: 3 },
    previews: [{ format: 'docx', url: '/preview/old.docx' }] };
}

function paper(headerRevision, job) {
  return { mode: 'draft_first_v1', content: { revision: 3, status: 'EDITABLE_DRAFT' },
    spec: { layout_preferences: { source: 'reference_major_layout_v1' },
      paper_header: headerRevision === null ? undefined : { revision: headerRevision, author: { mode: 'custom', name: '李四' } } },
    layout: { job }, artifacts: [] };
}

function apiStub(current, nextJob) {
  const calls = { prepare: [], paper: 0 };
  return {
    calls,
    async getWorkbenchSession() { return { version: 9 }; },
    async getDraftPaper() { calls.paper += 1; return current; },
    async prepareDraftLayout(id, version, key, outputFormat) {
      calls.prepare.push({ id, version, key, outputFormat });
      return paper(current.spec.paper_header?.revision ?? 0,
        { job_id: 'job-new', status: 'RUNNING', content_revision: 3, previews: [] });
    },
    async rebuildDraftLayout() { throw Error('unexpected rebuild'); },
    async buildDraftArtifacts() { throw Error('unexpected artifacts'); },
  };
}

test('matching header revision reuses the completed word preview', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const api = apiStub(paper(2, wordJob(2)));
  const result = await referencePrintPreview(api, 'sid', 'docx', false, 'k1', async () => {});
  assert.equal(api.calls.prepare.length, 0);
  assert.equal(result.file.download_url, '/preview/old.docx');
});

test('changed header revision regenerates instead of reusing the stale word', async () => {
  const { referencePrintPreview } = loadModule('referencePrintPreview');
  const current = paper(3, wordJob(2));
  const api = apiStub(current, null);
  api.getDraftPaper = async () => (api.calls.prepare.length
    ? paper(3, { job_id: 'job-new', status: 'COMPLETED', content_revision: 3, renderer_current: true,
      format: 'word', word_only: true, header_revision: 3,
      quality: { status: 'REVIEW', issues: [], checks_id: 'word_only' },
      visual_review: { status: 'REVIEW', can_continue: false, applied_repair_rounds: 0, issues: [], content_revision: 3 },
      previews: [{ format: 'docx', url: '/preview/new.docx' }] })
    : current);
  const result = await referencePrintPreview(api, 'sid', 'docx', false, 'k2', async () => {});
  assert.deepEqual(api.calls.prepare, [{ id: 'sid', version: 9, key: 'k2', outputFormat: 'word' }]);
  assert.equal(result.file.download_url, '/preview/new.docx');
});

test('author client sends trusted mode and name without XML', async () => {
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
  await client.savePaperHeader('sid', 7, 'custom', '李四', 'key-author');
  await client.savePaperHeader('sid', 7, 'blank', null, 'key-blank');
  await client.savePaperHeader('sid', 7, 'source', null, 'key-source');
  assert.deepEqual(requests[0].body, { target_version: 7, mode: 'custom', name: '李四' });
  assert.deepEqual(requests[1].body, { target_version: 7, mode: 'blank' });
  assert.equal(requests[0].key, 'key-author');
});
