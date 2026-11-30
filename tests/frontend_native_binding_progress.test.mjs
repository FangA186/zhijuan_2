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
const progress = load('pages/conversation/nativeBindingProgressState.ts');
const start = Date.parse('2026-10-22T00:00:00Z');
const snapshot = () => ({ task: { id: 'binding', run_id: 'run_real', started_at: new Date(start).toISOString() },
  native_binding: { job_id: 'binding', status: 'RUNNING', stage: 'parsing' } });
test('three confirmed stages and real overall duration replace fake percentages', () => {
  const value = progress.nativeBindingProgress(snapshot(), start + 61_000);
  assert.deepEqual(value.phases, ['原件保真检查', 'AI 图文绑定', '结构校验保存']);
  assert.equal(value.position, 1);
  assert.equal(value.duration, '1 分 1 秒');
  assert.equal(JSON.stringify(value).includes('%'), false);
  assert.equal(progress.nativeBindingProgress({ ...snapshot(), native_binding: {
    ...snapshot().native_binding, stage: 'validating' } }, start).position, 2);
});
test('unknown is not completion and completed timer freezes at saved timestamp', () => {
  const unknown = { ...snapshot(), native_binding: { ...snapshot().native_binding,
    status: 'RECONCILING', stage: 'reconciling' } };
  const state = progress.nativeBindingProgress(unknown, start + 120_000);
  assert.equal(state.unknown, true); assert.equal(state.position, 1);
  const completed = { ...snapshot(), native_binding: { ...snapshot().native_binding,
    status: 'COMPLETED', stage: 'done', updated_at: new Date(start + 100_000).toISOString() } };
  assert.equal(progress.nativeBindingProgress(completed, start + 600_000).duration, '1 分 40 秒');
});
test('missing or mismatched task never borrows another task timestamp', () => {
  const state = progress.nativeBindingProgress({ ...snapshot(), task: { id: 'other',
    started_at: new Date(start).toISOString() } }, start + 60_000);
  assert.equal(state.duration, null);
  assert.equal(progress.nativeBindingProgress(null, start), null);
});
test('clock hooks are stable before both empty and populated early returns', () => {
  const calls = []; const cleanups = [];
  global.window = { setInterval: () => 1, clearInterval: id => calls.push('clear:' + id) };
  const component = load('pages/conversation/NativeSourceBindingProgress.tsx', {
    react: { useState: fn => { calls.push('state'); return [fn(), () => {}]; },
      useEffect: fn => { calls.push('effect'); cleanups.push(fn()); } },
    './nativeBindingProgressState': progress,
  });
  assert.equal(component.NativeSourceBindingProgress({ snapshot: null }), null);
  const tree = component.NativeSourceBindingProgress({ snapshot: snapshot() });
  assert.deepEqual(calls, ['state', 'effect', 'state', 'effect']);
  assert.match(JSON.stringify(tree), /结构校验保存/);
  cleanups.forEach(fn => fn());
  assert.deepEqual(calls.slice(-2), ['clear:1', 'clear:1']);
});
