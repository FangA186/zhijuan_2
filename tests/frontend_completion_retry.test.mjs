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
const shared = load('pages/conversation/semanticRetryRequest.ts');
const requests = load('pages/conversation/completionRetryRequest.ts', { './semanticRetryRequest': shared });
const ui = load('pages/conversation/CompletionRetryAction.tsx');
const retry = { eligible: true, job_id: 'completion-1', error_code: 'TEMPLATE_COMPLETION_RECONCILE_TIMEOUT', reason: '可重试' };
const snapshot = { session_id: 's', version: 12, task: { id: 'completion-1', status: 'FAILED' }, completion_retry: retry };

test('only the current terminal completion job is retryable', () => {
  assert.equal(ui.canRetryCompletion(snapshot), true);
  for (const status of ['QUEUED', 'RUNNING', 'RECONCILING', 'COMPLETED', 'PARTIAL_FAILED', 'CANCELLED']) {
    const other = { ...snapshot, task: { id: 'completion-1', status } };
    assert.equal(ui.canRetryCompletion(other), false);
    assert.equal(ui.CompletionRetryAction({ snapshot: other, onRetry() {} }), null);
  }
  for (const change of [{ completion_retry: null }, { completion_retry: { ...retry, eligible: false } },
    { completion_retry: { ...retry, job_id: 'other' } }, { task: { id: 'other', status: 'FAILED' } }]) {
    assert.equal(ui.canRetryCompletion({ ...snapshot, ...change }), false);
  }
  assert.equal(ui.canRetryCompletion(snapshot, true), false);
  assert.equal(ui.canRetryCompletion(snapshot, false, true), false);
});

test('the card discloses the new call and keeps a disabled click side-effect free', () => {
  let called = 0;
  const tree = ui.CompletionRetryAction({ snapshot, pending: true, onRetry() { called++; } });
  const text = JSON.stringify(tree);
  assert.match(text, /可能再次计费/);
  assert.match(text, /旧运行与费用记录保留/);
  assert.match(text, /不会被重放/);
  const buttons = [];
  const walk = node => { if (!node || typeof node !== 'object') return;
    if (node.type === 'button') buttons.push(node);
    (Array.isArray(node.props?.children) ? node.props.children : [node.props?.children]).forEach(walk); };
  walk(tree);
  buttons[0].props.onClick();
  assert.equal(called, 0);
});

test('uncertain POST stays GET-only until the job or session changes', async () => {
  const previousWindow = globalThis.window;
  const store = new Map(), calls = [];
  globalThis.window = { sessionStorage: { getItem: k => store.get(k), setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k) } };
  const api = { retryWorkbenchCompletion: async (...args) => {
    calls.push(['POST', ...args]); throw Object.assign(Error('503'), { status: 503 }); },
    getWorkbenchSession: async id => { calls.push(['GET', id]); return snapshot; } };
  try {
    await assert.rejects(requests.completionRetryOperation(api, snapshot)('key-one'));
    await requests.completionRetryOperation(api, snapshot)('must-not-post');
    assert.equal(requests.completionRetryPending(snapshot), true);
    assert.deepEqual(calls.map(x => x[0]), ['POST', 'GET']);
    assert.deepEqual(calls[0], ['POST', 's', 12, 'completion-1', 'key-one']);
    assert.equal(requests.completionRetryPending({ ...snapshot, completion_retry: { ...retry, job_id: 'next' } }), false);
  } finally { globalThis.window = previousWindow; }
});

test('an authoritative admission rejection releases the latch for an explicit retry', async () => {
  const previousWindow = globalThis.window;
  try {
    for (const status of [409, 422, undefined, 408, 500]) {
      const store = new Map(), calls = [];
      globalThis.window = { sessionStorage: { getItem: k => store.get(k), setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k) } };
      const api = { retryWorkbenchCompletion: async () => { calls.push('POST'); throw Object.assign(Error('x'), { status }); },
        getWorkbenchSession: async () => { calls.push('GET'); return snapshot; } };
      const operation = requests.completionRetryOperation(api, snapshot);
      await assert.rejects(operation('original'));
      if ([409, 422].includes(status)) {
        assert.equal(requests.completionRetryPending(snapshot), false);
        await assert.rejects(operation('explicit-again'));
        assert.deepEqual(calls, ['POST', 'POST']);
      } else {
        await operation('new-key');
        assert.deepEqual(calls, ['POST', 'GET']);
        assert.equal([...store.values()][0], 'original');
      }
    }
  } finally { globalThis.window = previousWindow; }
});

test('API sends the previous job with explicit authorization and version headers', async () => {
  const { ApiWorkbench } = load('lib/apiWorkbench.ts', { './apiRegionalTemplates': { ApiRegionalTemplates: class {} } });
  const api = new ApiWorkbench(); let captured;
  api.workbenchRequest = async (...args) => { captured = args; return snapshot; };
  await api.retryWorkbenchCompletion('s/a', 12, 'completion-1', 'key');
  assert.equal(captured[0], 'sessions/s%2Fa/retry-completion');
  assert.equal(captured[1].headers['If-Match'], '12');
  assert.equal(captured[1].headers['Idempotency-Key'], 'key');
  assert.deepEqual(JSON.parse(captured[1].body), { previous_job_id: 'completion-1', authorize_new_call: true });
});
