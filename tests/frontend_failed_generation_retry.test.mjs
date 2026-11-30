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
const requests = load('pages/conversation/failedGenerationRetryRequest.ts', { './semanticRetryRequest': shared });
const ui = load('pages/conversation/FailedGenerationRetryAction.tsx');
const snapshot = { session_id: 's', version: 12, task: { id: 'gen', status: 'PARTIAL_FAILED' },
  workflow: { stage: 'partial_failed', generation_mode: 'student_only', generation_job_id: 'gen' },
  generation_retry: { eligible: true, generation_job_id: 'gen', job_version: 40, reason: '' } };
test('only the trusted current terminal student-only generation can retry failed slots', () => {
  assert.equal(ui.canRetryFailedGeneration(snapshot), true);
  for (const status of ['RUNNING', 'QUEUED', 'RECONCILING', 'PAUSED', 'COMPLETED', 'FAILED']) {
    const other = { ...snapshot, task: { id: 'gen', status } };
    assert.equal(ui.canRetryFailedGeneration(other), false);
    assert.equal(ui.FailedGenerationRetryAction({ snapshot: other, onRetry() {} }), null);
  }
  for (const change of [{ generation_retry: null }, { generation_retry: { ...snapshot.generation_retry, eligible: false } },
    { task: { id: 'different', status: 'PARTIAL_FAILED' } },
    { workflow: { ...snapshot.workflow, generation_job_id: 'different' } },
    { workflow: { ...snapshot.workflow, generation_mode: 'full' } },
    { workflow: { ...snapshot.workflow, generation_mode: 'full' }, spec: { generation_mode: 'student_only' } },
    { generation_retry: { ...snapshot.generation_retry, job_version: 0 } },
    { workflow: { ...snapshot.workflow, stage: 'generating' } }]) {
    assert.equal(ui.canRetryFailedGeneration({ ...snapshot, ...change }), false);
  }
  assert.equal(ui.canRetryFailedGeneration(snapshot, true), false);
  assert.equal(ui.canRetryFailedGeneration(snapshot, false, true), false);
});
test('visible disclosure retains completed questions and prior charges; disabled click has no side effect', () => {
  let called = 0;
  const tree = ui.FailedGenerationRetryAction({ snapshot, pending: true, onRetry() { called++; } });
  assert.match(JSON.stringify(tree), /已完成题将保留/);
  assert.match(JSON.stringify(tree), /可能再次计费/);
  assert.match(JSON.stringify(tree), /旧运行及费用记录保留/);
  tree.props.children[1].props.onClick();
  assert.equal(called, 0);
});
test('uncertain POST stays GET-only per terminal job version; a distinct failure round has a new explicit latch', async () => {
  const previousWindow = globalThis.window;
  const store = new Map(), calls = [];
  globalThis.window = { sessionStorage: { getItem: k => store.get(k), setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k) } };
  const api = { retryFailedWorkbenchGeneration: async (...args) => {
    calls.push(['POST', ...args]); throw Object.assign(Error('503'), { status: 503 }); },
    getWorkbenchSession: async id => { calls.push(['GET', id]); return snapshot; } };
  try {
    await assert.rejects(requests.failedGenerationRetryOperation(api, snapshot)('key-one'));
    await requests.failedGenerationRetryOperation(api, { ...snapshot, version: 13 })('must-not-post');
    assert.equal(requests.failedGenerationRetryPending(snapshot), true);
    const nextRound = { ...snapshot, generation_retry: { ...snapshot.generation_retry, job_version: 52 } };
    assert.equal(requests.failedGenerationRetryPending(nextRound), false);
    await assert.rejects(requests.failedGenerationRetryOperation(api, nextRound)('key-two'));
    assert.deepEqual(calls.map(x => x[0]), ['POST', 'GET', 'POST']);
    assert.deepEqual(calls[0], ['POST', 's', 12, 'gen', 'key-one']);
  } finally { globalThis.window = previousWindow; }
});
test('only authoritative 409/422 releases an admission latch; network/408/429/5xx keeps prior key', async () => {
  const previousWindow = globalThis.window;
  try {
    for (const status of [409, 422, undefined, 408, 429, 500, 503]) {
      const store = new Map(), calls = [];
      globalThis.window = { sessionStorage: { getItem: k => store.get(k), setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k) } };
      const api = { retryFailedWorkbenchGeneration: async () => { calls.push('POST'); throw Object.assign(Error('409'), { status }); },
        getWorkbenchSession: async () => { calls.push('GET'); return snapshot; } };
      const operation = requests.failedGenerationRetryOperation(api, snapshot);
      await assert.rejects(operation('original'));
      if ([409, 422].includes(status)) {
        assert.equal(requests.failedGenerationRetryPending(snapshot), false);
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
test('API sends only explicit failed-job authorization with version and idempotency headers', async () => {
  const { ApiWorkbench } = load('lib/apiWorkbench.ts', { './apiRegionalTemplates': { ApiRegionalTemplates: class {} } });
  const api = new ApiWorkbench(); let captured;
  api.workbenchRequest = async (...args) => { captured = args; return snapshot; };
  await api.retryFailedWorkbenchGeneration('s/a', 12, 'gen', 'key');
  assert.equal(captured[0], 'sessions/s%2Fa/retry-failed-generation');
  assert.equal(captured[1].headers['If-Match'], '12');
  assert.equal(captured[1].headers['Idempotency-Key'], 'key');
  assert.deepEqual(JSON.parse(captured[1].body), { generation_job_id: 'gen', authorize_new_call: true });
});
