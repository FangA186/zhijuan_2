import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const appRequire = createRequire(new URL('../apps/web/package.json', import.meta.url));
const source = readFileSync(new URL('../apps/web/src/pages/conversation/ConversationTaskFeedback.tsx', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX,
} }).outputText;
const exports = {};
new Function('require', 'exports', code)(name => name === 'react'
  ? { useEffect() {}, useState: initial => [typeof initial === 'function' ? initial() : initial, () => {}] }
  : appRequire(name), exports);
const text = node => node == null || typeof node === 'boolean' ? ''
  : typeof node !== 'object' ? String(node)
    : Array.isArray(node) ? node.map(text).join('') : text(node.props.children);
const render = task => text(exports.ConversationTaskFeedback({ task }));
const task = { id: 'current-task', status: 'RUNNING', stage: 'parsing', progress: 0 };

test('legacy parsing task gives a readable stage without fabricated percentage or raw error', () => {
  const result = render({ ...task, error: 'RAW_MODEL_JSON_AND_PRIVATE_REASONING' });
  assert.match(result, /AI 解析/);
  assert.match(result, /当前服务仅提供阶段信息/);
  assert.doesNotMatch(result, /0%|RAW_MODEL_JSON|PRIVATE_REASONING|个大题|已用时/);
});

test('feedback shows only server counts and task-bound diagnostics', () => {
  const result = render({ ...task, run_id: 'run_safe', error_code: 'SAFE_CODE', feedback: {
    source_pages: 4, received_chars: 18265, updated_at: '2026-10-11T06:00:01Z',
    section_count: 5, question_count: 28, unresolved_count: 0,
  } });
  assert.match(result, /输入页面 4 页\/张/);
  assert.match(result, /结构字符：18265/);
  assert.match(result, /最近更新/);
  assert.match(result, /本次已校验结构：5 个大题 · 28 个小题 · 0 项待确认/);
  assert.match(result, /运行 ID：run_safe/);
  assert.match(result, /任务 ID：current-task/);
  const next = render({ ...task, id: 'next-task' });
  assert.doesNotMatch(next, /18265|28 个小题|run_safe/);
});

test('result unknown is never called complete and diagnosis never renders raw errors', () => {
  for (const error_code of ['HERMES_UPSTREAM_RESULT_UNKNOWN', 'HERMES_STREAM_INCOMPLETE']) {
    const result = render({ ...task, status: 'RECONCILING', error_code, error: '{raw output}' });
    assert.match(result, /连接中断/);
    assert.match(result, /结果待核对/);
    assert.match(result, /不会自动重新发起解析/);
    assert.doesNotMatch(result, /已完成|raw output/);
  }
  assert.match(render({ ...task, status: 'FAILED' }), /本次处理未完成/);
  assert.match(render({ ...task, status: 'COMPLETED' }), /已完成/);
  const partial = render({ ...task, status: 'PARTIAL_FAILED', stage: 'generating' });
  assert.match(partial, /部分题目生成失败/);
  assert.doesNotMatch(partial, /本次任务已完成/);
  const generating = render({ ...task, stage: null, completed_questions: 25, total_questions: 76 });
  assert.match(generating, /25 \/ 76 道题/);
  assert.doesNotMatch(generating, /已完成/);
});

test('elapsed time stops at recorded terminal update and invalid counts are omitted', () => {
  const feedback = { started_at: '2026-10-11T06:00:00Z', updated_at: '2026-10-11T06:01:05Z' };
  const now = Date.parse('2026-10-11T06:03:00Z');
  assert.equal(exports.elapsedLabel({ ...task, feedback }, now), '3 分 0 秒');
  assert.equal(exports.elapsedLabel({ ...task, status: 'FAILED', feedback }, now), '1 分 5 秒');
  assert.equal(exports.elapsedLabel({ ...task, status: 'FAILED', feedback: { started_at: feedback.started_at } }, now), null);
  const result = render({ ...task, feedback: { received_chars: -1, question_count: NaN, section_count: 1.5 } });
  assert.doesNotMatch(result, /结构字符|个小题|个大题/);
});

test('stage history is bounded and stage names remain readable', () => {
  const events = Array.from({ length: 20 }, (_, index) => ({
    at: '2026-10-11T06:00:00Z', stage: 'validating', message: `记录-${index};`,
  }));
  const result = render({ ...task, feedback: { events } });
  assert.doesNotMatch(result, /记录-0;/);
  assert.match(result, /校验 · 记录-19;/);
  assert.equal((result.match(/记录-/g) || []).length, 6);
  assert.equal(exports.taskStageLabel({ ...task, stage: 'preprocessing' }), '预处理');
  assert.equal(exports.taskStageLabel({ ...task, stage: 'rendering' }), '生成空白文件');
  assert.equal(exports.taskStageLabel({ ...task, stage: 'private-provider-name' }), '处理阶段待确认');
});

test('queued parsing has not started', () => {
  const result = render({ ...task, status: 'QUEUED', stage: 'parsing' });
  assert.match(result, /等待处理/);
  assert.doesNotMatch(result, /AI 解析/);
});

test('parser failure exposes trusted cause and action without opening diagnostics', () => {
  const result = render({ ...task, kind: 'template_parse', status: 'FAILED', error: 'RAW_SECRET',
    failure: { summary: '模型服务繁忙（HTTP 503）；已重试 4/5 次，未返回有效结构。', action: '原件已保留，无需重新上传；稍后重试。' },
    feedback: { message: '结构解析未能确认' } });
  assert.match(result, /HTTP 503/);
  assert.match(result, /无需重新上传/);
  assert.doesNotMatch(result, /RAW_SECRET|请保留诊断信息用于排查|结构解析未能确认/);
});

test('running retry feedback uses actual counts without claiming completion', () => {
  const result = render({ ...task, feedback: { upstream: { retry_count: 4, retry_limit: 5, reason: 'SERVER', http_status: 500 } } });
  assert.match(result, /模型服务繁忙或内部错误（HTTP 500）/);
  assert.match(result, /已重试 4\/5 次，正在等待模型结果/);
  assert.doesNotMatch(result, /已完成/);
});
