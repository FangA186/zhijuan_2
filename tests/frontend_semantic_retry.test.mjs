import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
function load(path, deps = {}) {
  const source = readFileSync(new URL(`../apps/web/src/${path}`, import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText;
  const exports = {};
  new Function('require', 'exports', code)(name => deps[name] || {
    jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }) }, exports);
  return exports;
}
const ui = load('pages/conversation/SemanticRetryAction.tsx');
const snapshot = { session_id: 's', version: 7, native_layout: {}, task: { id: 'old', status: 'RECONCILING' },
  semantic_retry: { eligible: true, previous_job_id: 'old', reason: '' } };
test('only trusted exact reconciling semantic eligibility permits explicit retry', () => {
  assert.equal(ui.canRetrySemantics(snapshot), true);
  for (const status of ['QUEUED', 'RUNNING', 'FAILED', 'COMPLETED', 'PARTIAL_FAILED', 'PAUSED']) {
    const other = { ...snapshot, task: { id: 'old', status } };
    assert.equal(ui.canRetrySemantics(other), false);
    assert.equal(ui.SemanticRetryAction({ snapshot: other, onRetry() {} }), null);
  }
  for (const change of [{ semantic_retry: null }, { semantic_retry: { ...snapshot.semantic_retry, eligible: false } },
    { task: { id: 'different', status: 'RECONCILING' } }, { native_layout: null }, { workflow: { stage: 'generating' } }]) {
    assert.equal(ui.canRetrySemantics({ ...snapshot, ...change }), false);
  }
  assert.equal(ui.canRetrySemantics(snapshot, true), false);
  assert.equal(ui.canRetrySemantics(snapshot, false, true), false);
});
test('button discloses unknown fees and never invokes disabled action', () => {
  let called = 0;
  for (const [busy, pending] of [[true, false], [false, true], [false, false]]) {
    const tree = ui.SemanticRetryAction({ snapshot, busy, pending, onRetry() { called++; } });
    assert.match(JSON.stringify(tree), /费用仍待核对/);
    assert.match(JSON.stringify(tree), /旧记录保留/);
    tree.props.children[1].props.onClick();
  }
  assert.equal(called, 1);
});
test('uncertain POST is never replayed, even with another key or a rebuilt operation', async () => {
  const previousWindow = globalThis.window;
  const store = new Map();
  globalThis.window = { sessionStorage: { getItem: k => store.get(k), setItem: (k, v) => store.set(k, v) } };
  try {
    const requests = load('pages/conversation/semanticRetryRequest.ts');
    const calls = [];
    const api = { retryWorkbenchSemantics: async (...args) => { calls.push(['POST', ...args]); throw Error('timeout'); },
      getWorkbenchSession: async id => { calls.push(['GET', id]); return snapshot; } };
    const operation = requests.semanticRetryOperation(api, snapshot);
    await assert.rejects(operation('first-key'), /timeout/);
    await operation('another-key');
    await requests.semanticRetryOperation(api, { ...snapshot, version: 8 })('third-key');
    assert.deepEqual(calls, [['POST', 's', 7, 'old', 'first-key'], ['GET', 's'], ['GET', 's']]);
    assert.equal(requests.semanticRetryPending(snapshot), true);
    assert.equal(requests.semanticRetryPending({ ...snapshot, semantic_retry: { previous_job_id: 'new' } }), false);
  } finally { globalThis.window = previousWindow; }
});
test('client sends explicit authorization, frozen session version and idempotency key', async () => {
  const { ApiWorkbench } = load('lib/apiWorkbench.ts', { './apiRegionalTemplates': { ApiRegionalTemplates: class {} } });
  const api = new ApiWorkbench();
  let request;
  api.workbenchRequest = async (...args) => { request = args; return snapshot; };
  await api.retryWorkbenchSemantics('s/a', 7, 'old', 'key');
  assert.equal(request[0], 'sessions/s%2Fa/semantic-rebind-retry');
  assert.equal(request[1].headers['If-Match'], '7');
  assert.equal(request[1].headers['Idempotency-Key'], 'key');
  assert.deepEqual(JSON.parse(request[1].body), { previous_job_id: 'old', authorize_new_call: true });
});

test('known admission 409/422 releases only its key for a fresh explicit attempt', async () => {
  const previousWindow = globalThis.window;
  const store = new Map();
  globalThis.window = { sessionStorage: { getItem: k => store.get(k), setItem: (k, v) => store.set(k, v),
    removeItem: k => store.delete(k) } };
  try {
    const requests = load('pages/conversation/semanticRetryRequest.ts');
    for (const status of [409, 422]) {
      const calls = [];
      const api = { getWorkbenchSession: async () => snapshot,
        retryWorkbenchSemantics: async (...args) => { calls.push(args); throw Object.assign(Error('rejected'), { status }); } };
      const operation = requests.semanticRetryOperation(api, snapshot);
      await assert.rejects(operation('rejected-key'));
      assert.equal(requests.semanticRetryPending(snapshot), false);
      await assert.rejects(operation('new-explicit-key'));
      assert.deepEqual(calls.map(args => args[3]), ['rejected-key', 'new-explicit-key']);
    }
  } finally { globalThis.window = previousWindow; }
});
test('unknown HTTP failures and misleading message text retain the original pending key', async () => {
  const previousWindow = globalThis.window;
  try {
    const requests = load('pages/conversation/semanticRetryRequest.ts');
    for (const status of [undefined, 408, 429, 500, 503]) {
      const store = new Map(), calls = [];
      globalThis.window = { sessionStorage: { getItem: k => store.get(k), setItem: (k, v) => store.set(k, v),
        removeItem: k => store.delete(k) } };
      const api = { getWorkbenchSession: async () => { calls.push('GET'); return snapshot; },
        retryWorkbenchSemantics: async () => { calls.push('POST'); throw Object.assign(Error('409 rejected'), { status }); } };
      const operation = requests.semanticRetryOperation(api, snapshot);
      await assert.rejects(operation('original-key'));
      assert.equal(requests.semanticRetryPending(snapshot), true);
      await operation('different-key');
      assert.deepEqual(calls, ['POST', 'GET']);
      assert.equal([...store.values()][0], 'original-key');
    }
  } finally { globalThis.window = previousWindow; }
});
