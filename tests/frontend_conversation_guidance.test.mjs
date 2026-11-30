import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const source = readFileSync(new URL('../apps/web/src/lib/apiWorkbench.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText;
class Base {
  baseUrl = '/v1';
  async responseJson(response) {
    if (!response.ok) throw Object.assign(new Error('版本冲突'), { status: response.status });
    return response.json();
  }
}
const exports = {};
new Function('require', 'exports', code)(() => ({ ApiRegionalTemplates: Base }), exports);
const api = new exports.ApiWorkbench();
const calls = [];
const previous = globalThis.fetch;
try {
  const snapshot = { session_id: 's-guidance-1', version: 2, guidance: { stage: 'in_progress' } };
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    return { ok: true, json: async () => snapshot };
  };
  const values = { grade_label: '七年级', module: '七年级上册' };
  const res = await api.submitWorkbenchGuidance('s-guidance-1', 1, values, 'key-123', true, true);
  assert.deepEqual(res, snapshot);
  assert.equal(calls[0].url, '/v1/workbench/sessions/s-guidance-1/guidance');
  assert.equal(calls[0].options.headers['Idempotency-Key'], 'key-123');
  assert.deepEqual(JSON.parse(calls[0].options.body), {
    target_version: 1, values, confirm_and_continue: true, acknowledge_source_completeness: true,
  });
  console.log('PASS: submitWorkbenchGuidance sends correct payload and Idempotency-Key');
} finally { globalThis.fetch = previous; }
