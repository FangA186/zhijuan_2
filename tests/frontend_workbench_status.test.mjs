import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const source = readFileSync(new URL('../apps/web/src/pages/conversation/workbenchStatus.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
const exports = {};
new Function('require', 'exports', code)(() => ({}), exports);
const { workbenchStatus, statusFiles } = exports;

const base = { session_id: 's', version: 3, messages: [], files: [], task: null, workflow: null, guidance: null };
const eligible = { eligible: true, job_id: 'c1', error_code: 'TEMPLATE_COMPLETION_RECONCILE_TIMEOUT', reason: '可重试' };

test('a terminal completion failure with a trusted retry becomes a one-click action', () => {
  const snapshot = { ...base, task: { id: 'c1', status: 'FAILED' }, completion_retry: eligible };
  const status = workbenchStatus(snapshot);
  assert.equal(status.tone, 'warning');
  assert.deepEqual(status.action, { label: '重新补齐题型与分值', kind: 'retry-completion' });
  assert.match(status.detail, /一键重新补齐/);
});

test('failed tasks without a trusted retry fall back to the actions panel', () => {
  const snapshot = { ...base, task: { id: 'x', status: 'FAILED', error: '未完成' } };
  assert.equal(workbenchStatus(snapshot).action.kind, 'panel');
  assert.equal(workbenchStatus(snapshot).action.panel, 'actions');
  const repairing = { ...base, task: { id: 'x', status: 'FAILED' }, structure_repair: { eligible: true } };
  assert.deepEqual(workbenchStatus(repairing).action, { label: '修复结构绑定', kind: 'retry-structure' });
});

test('partial failure only retries slots through the trusted projection', () => {
  const retry = { ...base, task: { id: 'g', status: 'PARTIAL_FAILED' },
    generation_retry: { eligible: true, generation_job_id: 'g', job_version: 2, reason: '' } };
  assert.equal(workbenchStatus(retry).action.kind, 'retry-generation');
  const closed = { ...retry, generation_retry: { ...retry.generation_retry, eligible: false } };
  assert.equal(workbenchStatus(closed).action.panel, 'actions');
});

test('active and reconciling tasks never show a retry action', () => {
  for (const status of ['QUEUED', 'RUNNING']) {
    const view = workbenchStatus({ ...base, task: { id: 'j', status }, completion_retry: eligible });
    assert.equal(view.action, undefined);
    assert.equal(view.tone, 'active');
  }
  const reconciling = workbenchStatus({ ...base, task: { id: 'j', status: 'RECONCILING' } });
  assert.equal(reconciling.action.kind, 'reload');
  assert.match(reconciling.detail, /不会自动重发/);
});

test('a failed or blocked workflow never falls back to the requirements form', () => {
  const failed = workbenchStatus({ ...base, workflow: { stage: 'failed', failure_reason: '参考版式渲染未通过', summary: '未登记文件' },
    guidance: { stage: 'ready_for_input', missing_fields: ['教材'] } });
  assert.equal(failed.title, '出卷未完成');
  assert.match(failed.detail, /渲染未通过/);
  assert.equal(failed.action.panel, 'actions');
  const blocked = workbenchStatus({ ...base, workflow: { stage: 'blocked', summary: '等待版式' },
    guidance: { stage: 'ready_for_input' } });
  assert.equal(blocked.title, '出卷被阻塞');
  assert.equal(blocked.action.panel, 'files');
});

test('requirements, files and idle states route to their rail panel', () => {
  const requirements = workbenchStatus({ ...base, guidance: { stage: 'ready_for_input', missing_fields: ['教材', '范围'] } });
  assert.equal(requirements.action.panel, 'requirements');
  assert.deepEqual(requirements.missing, ['教材', '范围']);
  assert.match(requirements.detail, /2 项/);
  const generated = workbenchStatus({ ...base, workflow: { stage: 'completed', summary: '' },
    files: [{ id: 'f', kind: 'generated', status: 'READY' }] });
  assert.equal(generated.action.panel, 'files');
  assert.equal(generated.tone, 'success');
  assert.equal(workbenchStatus(base).action.panel, 'requirements');
  assert.equal(workbenchStatus(null).tone, 'idle');
});

test('blocking reasons stay visible but bounded and files keep newest-ready order', () => {
  const guidance = { stage: 'ready_for_input', blocking_reasons: ['a', 'b', 'c', 'd', 'e', 'f', 'g'] };
  assert.equal(workbenchStatus({ ...base, guidance }).blockers.length, 6);
  const files = [{ id: '1', kind: 'generated', status: 'READY' }, { id: '2', kind: 'original', status: 'READY' },
    { id: '3', kind: 'generated', status: 'FAILED' }, { id: '4', kind: 'generated', status: 'READY' }];
  assert.deepEqual(statusFiles({ ...base, files }).map(file => file.id), ['4', '1']);
});
