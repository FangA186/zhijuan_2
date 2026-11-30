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
new Function('require', 'exports', code)(() => ({ ApiRegionalTemplates: Base, ApiCurriculumSelection: Base }), exports);
const api = new exports.ApiWorkbench();
const calls = [];
const previous = globalThis.fetch;
try {
  const snapshot = { session_id: 's/1', version: 4, messages: [], files: [] };
  globalThis.fetch = async (url, options) => {
    calls.push({ url, options });
    return { ok: true, json: async () => snapshot };
  };
  const payload = { message_id: 'm1', target_version: 3, text: '总分改成100', role: 'teacher' };
  assert.deepEqual(await api.sendWorkbenchMessage('s/1', payload), snapshot);
  assert.equal(calls[0].url, '/v1/workbench/sessions/s%2F1/messages');
  assert.equal(calls[0].options.headers['Idempotency-Key'], 'm1');
  assert.deepEqual(JSON.parse(calls[0].options.body), payload);
  await api.undoWorkbenchCommand('s/1', 'c1', 4, 'u1');
  assert.equal(calls[1].options.headers['Idempotency-Key'], 'u1');
  assert.deepEqual(JSON.parse(calls[1].options.body), { command_id: 'c1', target_version: 4 });
  globalThis.fetch = async () => ({ ok: false, status: 412 });
  await assert.rejects(api.sendWorkbenchMessage('s/1', payload), error => error.status === 412);
  console.log('PASS: message and undo retain IDs/versions; HTTP conflict never returns success');
} finally { globalThis.fetch = previous; }
