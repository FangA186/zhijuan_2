import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
function load(path, deps = {}) {
  const source = readFileSync(new URL('../apps/web/src/' + path, import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText;
  const exports = {};
  new Function('require', 'exports', code)(name => deps[name] || {
    jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }) }, exports);
  return exports;
}
const memory = new Map();
global.window = { sessionStorage: { getItem: key => memory.get(key) || null,
  setItem: (key, value) => memory.set(key, value), removeItem: key => memory.delete(key) } };
const helper = load('pages/conversation/nativeBindingRequest.ts');
const ui = load('pages/conversation/NativeBindingActions.tsx', {
  react: { useState: value => [value, () => {}] }, './nativeBindingRequest': helper, '../../lib/api': { api: {} },
});
const base = () => ({ session_id: 'session', version: 8, structure: {},
  workflow: { stage: 'blocked', plan_id: 'planner' }, task: { id: 'planner', status: 'COMPLETED' },
  native_binding: { eligible: true, can_retry: false } });
test('binding needs server eligibility, quiet task and persisted once-POST latch', () => {
  memory.clear(); const snapshot = base();
  assert.equal(helper.canNativeAction(snapshot, 'bind'), true);
  for (const status of ['QUEUED', 'RUNNING', 'RECONCILING', 'PAUSED']) {
    assert.equal(helper.canNativeAction({ ...snapshot, task: { status } }, 'bind'), false);
  }
  assert.equal(helper.canNativeAction({ ...snapshot, native_binding: { eligible: false } }, 'bind'), false);
  assert.equal(helper.canNativeAction(snapshot, 'bind', true), false);
});
test('uncertain POST survives helper recreation and permits GET only', async () => {
  memory.clear(); let posts = 0; let reads = 0;
  const api = { async startNativeBinding() { posts++; throw Object.assign(new Error('unknown'), { status: 503 }); },
    async getWorkbenchSession() { reads++; return base(); } };
  await assert.rejects(helper.performNativeAction(api, base(), 'bind', 'key'));
  await helper.performNativeAction(api, base(), 'bind', 'another');
  assert.equal(posts, 1); assert.equal(reads, 1);
});
test('authoritative admission rejection unlocks only later explicit operation', async () => {
  for (const status of [409, 412, 422]) {
    memory.clear();
    const api = { async startNativeBinding() { throw Object.assign(new Error('rejected'), { status }); } };
    await assert.rejects(helper.performNativeAction(api, base(), 'bind', 'key'));
    assert.equal(helper.nativeActionPending(base(), 'bind'), false);
  }
});
test('resume uses exact existing plan identity and never planning or ordinary layout', async () => {
  memory.clear(); let args;
  const snapshot = { ...base(), native_layout: {}, plan_resume: { eligible: true,
    plan_job_id: 'planner', plan_hash: 'a'.repeat(64), layout_mode: 'native' } };
  const api = { async resumeGenerationFromPlan(...values) { args = values; return snapshot; } };
  await helper.performNativeAction(api, snapshot, 'resume', 'key');
  assert.deepEqual(args, ['session', 8, 'planner', 'a'.repeat(64), 'native', 'key']);
  memory.clear();
  assert.equal(helper.canNativeAction({ ...snapshot, plan_resume: { ...snapshot.plan_resume, layout_mode: 'standard' } }, 'resume'), false);
});
test('queued preparation AI binding and unknown labels never fabricate progress', () => {
  const snapshot = base();
  assert.match(ui.nativeBindingLabel({ ...snapshot, native_binding: { status: 'QUEUED' } }), /尚未开始/);
  assert.match(ui.nativeBindingLabel({ ...snapshot, native_binding: { status: 'RUNNING', stage: 'preprocessing' } }), /尚未开始 AI/);
  assert.match(ui.nativeBindingLabel({ ...snapshot, task: { id: 'binding', run_id: 'run_original' }, native_binding: { job_id: 'binding', status: 'RUNNING', stage: 'parsing' } }), /一次 AI/);
  assert.match(ui.nativeBindingLabel({ ...snapshot, native_binding: { status: 'RECONCILING' } }), /不会重新/);
});
test('visible entry explains original layout fees and keeping blueprint', () => {
  memory.clear();
  const tree = ui.NativeBindingActions({ snapshot: base(), onReload: async () => {} });
  assert.match(JSON.stringify(tree), /完成原生版式绑定/);
  assert.match(JSON.stringify(tree), /模型费用/);
  assert.match(JSON.stringify(tree), /不会重复规划/);
});

test('native binding entry stays hidden while requirements still need confirmation', () => {
  const tree = ui.NativeBindingActions({ snapshot: { ...base(), guidance: { stage: 'ready_for_input' } }, onReload: async () => {} });
  assert.equal(tree, null);
});
