import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const exports = {};
new Function('exports', ts.transpileModule(readFileSync(new URL('../apps/web/src/pages/conversation/analysisProgress.ts', import.meta.url), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText)(exports);
const now = Date.parse('2026-10-21T10:10:00Z');
const snapshot = { session_id: 's', messages: [{ id: 'm', role: 'user', created_at: '2026-10-21T10:00:00Z', execution: { status: 'PENDING' } }],
  task: { id: 'j', kind: 'template_parse', message_id: 'm', created_at: '2026-10-21T10:00:00Z', status: 'QUEUED', stage: 'queued' } };

test('offline background stops queue animation and reports blocked without inventing a job failure', () => {
  const view = exports.analysisProgress({ ...snapshot, execution_runtime: { ready: false } }, now);
  assert.equal(view.blocked, true); assert.equal(view.spinning, false);
  assert.match(view.title, /后台.*不可用/); assert.match(view.detail, /尚未开始/);
  assert.equal(view.terminal, false); assert.deepEqual(view.phases, []);
  assert.equal(snapshot.task.status, 'QUEUED');
});
test('offline running result stays unknown; cancellation and real failure retain their precedence', () => {
  const runtime = { execution_runtime: { ready: false } };
  const view = exports.analysisProgress({ ...snapshot, ...runtime, task: { ...snapshot.task, status: 'RUNNING', stage: 'parsing' } }, now);
  assert.equal(view.spinning, false); assert.match(view.detail, /结果.*核对/);
  assert.equal(exports.analysisProgress({ ...snapshot, ...runtime, task: { ...snapshot.task, status: 'CANCELLED' } }, now), null);
  const failed = exports.analysisProgress({ ...snapshot, ...runtime, task: { ...snapshot.task, status: 'FAILED', error: '真实失败' } }, now);
  assert.equal(failed.detail, '真实失败'); assert.equal(failed.terminal, true);
});

test('queued ten minutes is waiting, not AI analysis, and has no fabricated percent', () => {
  const view = exports.analysisProgress(snapshot, now);
  assert.equal(view.elapsed, '10 分 0 秒');
  assert.equal(view.elapsedLabel, '已排队');
  assert.match(view.detail, /AI 尚未开始/);
  assert.match(view.detail, /排队时间较长/);
  assert.equal(view.position, 0);
  assert.equal(view.percent, undefined);
});

test('active analysis reports actual counts and separates stage time from job time', () => {
  const task = { ...snapshot.task, status: 'RUNNING', stage: 'parsing', started_at: '2026-10-21T10:08:00Z',
    feedback: { source_pages: 6, received_chars: 1200, last_output_at: '2026-10-21T10:09:50Z',
      events: [{ stage: 'parsing', at: '2026-10-21T10:09:00Z' }] } };
  const view = exports.analysisProgress({ ...snapshot, task }, now);
  assert.equal(view.elapsed, '2 分 0 秒'); assert.equal(view.phaseElapsed, '1 分 0 秒');
  assert.equal(view.pages, 6); assert.equal(view.received, 1200); assert.equal(view.lastOutput, '10 秒');
  assert.match(view.title, /AI/);
});

test('unknown result stays reconciling without retry, and exact task message identity is required', () => {
  const view = exports.analysisProgress({ ...snapshot, task: { ...snapshot.task, status: 'RECONCILING', stage: 'reconciling' } }, now);
  assert.match(view.detail, /核对原任务/); assert.equal(view.reconciling, true);
  assert.equal(exports.analysisProgress({ ...snapshot, task: { ...snapshot.task, message_id: 'foreign' } }, now), null);
  assert.equal(exports.analysisProgress({ ...snapshot, task: { ...snapshot.task, status: 'COMPLETED' } }, now), null);
});

test('terminal failure with pending historical message shows a stopped card without a fake running clock', () => {
  const view = exports.analysisProgress({ ...snapshot, task: { ...snapshot.task, status: 'FAILED',
    stage: 'failed', error: '本地解析阶段已过期；原任务保留，不自动重发。' } }, now);
  assert.equal(view.terminal, true); assert.match(view.title, /已停止/);
  assert.match(view.detail, /已过期/); assert.deepEqual(view.phases, []);
  assert.equal(exports.analysisProgress({ ...snapshot, messages: [{ ...snapshot.messages[0],
    execution: { status: 'FAILED' } }], task: { ...snapshot.task, status: 'FAILED' } }, now), null);
});

test('template completion shows its own live stage before specification starts generating', () => {
  const task = { ...snapshot.task, kind: 'template_completion', status: 'RUNNING', stage: 'planning',
    started_at: '2026-10-21T10:08:00Z', run_id: 'run_real' };
  const view = exports.analysisProgress({ ...snapshot, task, workflow: { stage: 'specification' } }, now);
  assert.match(view.title, /补齐题型与分值/); assert.match(view.detail, /尚未开始生成题目/);
  assert.equal(view.elapsed, '2 分 0 秒'); assert.equal(view.position, 1);
  assert.equal(view.phases[1], '补齐题型与分值'); assert.equal(view.percent, undefined);
  const pending = exports.analysisProgress({ ...snapshot, task: { ...task, status: 'RECONCILING' } }, now);
  assert.match(pending.detail, /核对原任务/); assert.equal(pending.reconciling, true);
});
