import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

function clientWithFetch(fetch) {
  const source = readFileSync(new URL('../apps/web/src/lib/apiCandidates.ts', import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
  } }).outputText;
  class ApiGeneration {
    baseUrl = 'https://example.invalid/v1';
    isMockMode = false;
    async responseJson(response) {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    }
  }
  const exports = {};
  const require = name => {
    if (name === './apiGeneration') return { ApiGeneration };
    if (name === './apiBase') return { STORAGE_KEYS: {} };
    if (name === './mockData') return {};
    throw new Error(`Unexpected dependency ${name}`);
  };
  new Function('require', 'exports', 'fetch', code)(require, exports, fetch);
  return new exports.ApiCandidates();
}

test('editing sends the original receipt as If-Match, strips sidecar and retains the new receipt', async () => {
  const requests = [];
  const canonical = { public: { local_id: 'q1' }, private: { answers: [] } };
  const client = clientWithFetch(async (url, options) => {
    requests.push({ url, options });
    return new Response(JSON.stringify({ ...canonical, edit_revision: 'new-receipt' }));
  });
  const result = await client.updateCandidate({ ...canonical, edit_revision: 'read-receipt' });
  assert.equal(requests.length, 1);
  assert.equal(requests[0].options.method, 'PUT');
  assert.equal(requests[0].options.headers['If-Match'], '"read-receipt"');
  assert.deepEqual(JSON.parse(requests[0].options.body), canonical);
  assert.equal(result.edit_revision, 'new-receipt');
});

test('missing or stale receipt never triggers a latest-version GET or an implicit save retry', async () => {
  let calls = 0;
  const client = clientWithFetch(async () => { calls++; return new Response('{}', { status: 412 }); });
  const candidate = { public: { local_id: 'q1' }, private: { answers: [] } };
  await assert.rejects(client.updateCandidate(candidate), /缺少题目编辑版本/);
  assert.equal(calls, 0);
  await assert.rejects(client.updateCandidate({ ...candidate, edit_revision: 'stale' }), /412/);
  assert.equal(calls, 1);
});
