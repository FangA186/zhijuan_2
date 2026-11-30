import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const requireApp = createRequire(new URL('../apps/web/package.json', import.meta.url));
const source = readFileSync(new URL('../apps/web/src/pages/conversation/SubmissionFeedback.tsx', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText;
const exports = {};
new Function('require', 'exports', code)(name => name.startsWith('./') ? new Proxy({}, { get: () => () => null }) : requireApp(name), exports);
const text = value => value == null || typeof value === 'boolean' ? '' : Array.isArray(value) ? value.map(text).join('') : typeof value === 'object' ? text(value.props?.children) : String(value);
const base = { messages: [{ id: 'm', role: 'user', text: '要求', execution: { status: 'APPLIED' } }], task: { id: 't', status: 'COMPLETED' }, guidance: { stage: 'ready_for_input' } };
const render = (snapshot, sending = false, error = '') => text(exports.SubmissionFeedback({ snapshot, sending, error, onNext() {}, onExport() {}, onOpenSession() {} }));

test('submission offers a next step only after trusted readiness', () => {
  assert.match(render(base), /去确认出卷要求/);
  assert.doesNotMatch(render(base, true), /去确认出卷要求/);
  assert.match(render(base, true), /正在提交/);
  assert.doesNotMatch(render(base, false, '请求失败'), /去确认出卷要求/);
});

test('unknown, failed and pending outcomes never look ready', () => {
  for (const status of ['QUEUED', 'RUNNING', 'PAUSED', 'RECONCILING', 'FAILED', 'PARTIAL_FAILED', 'CANCELLED']) {
    assert.doesNotMatch(render({ ...base, task: { id: 't', status } }), /去确认出卷要求/);
  }
  assert.match(render({ ...base, task: { id: 't', status: 'RECONCILING' } }), /不会自动重发/);
  assert.match(render({ ...base, task: null, messages: [{ ...base.messages[0], execution: { status: 'PENDING' } }] }), /等待处理状态/);
  assert.match(render({ ...base, messages: [{ ...base.messages[0], execution: { status: 'PENDING' } }] }), /等待处理状态/);
  for (const status of ['REJECTED', 'CONFLICT', 'FAILED']) assert.doesNotMatch(render({ ...base, messages: [{ ...base.messages[0], execution: { status } }] }), /去确认出卷要求/);
});

test('current explained parser failure suppresses duplicate historical replies only for its message', () => {
  const snapshot = { ...base, task: { id: 't', kind: 'template_parse', message_id: 'm', status: 'FAILED', failure: { summary: 'specific', action: 'retry' } },
    messages: [base.messages[0], { id: 'assistant:m', role: 'assistant', text: 'OLD_GENERIC_FAILURE' }] };
  assert.doesNotMatch(render(snapshot), /OLD_GENERIC_FAILURE|本次处理未完成，请查看处理记录/);
  assert.match(render({ ...snapshot, task: { ...snapshot.task, message_id: 'different' } }), /OLD_GENERIC_FAILURE/);
});
