import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const source = readFileSync(new URL('../apps/web/src/lib/templateParseDisplay.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
const display = {};
new Function('exports', code)(display);

test('parser stages and unreported usage use teacher-facing text without inventing zero', () => {
  assert.equal(display.templateParseStage('QUEUED'), '排队中');
  assert.equal(display.templateParseStage('reconciling'), '等待核实解析结果');
  assert.equal(display.templateParseStage('provider_implementation_name'), '等待服务端进度');
  assert.equal(display.templateParseUsage({ usage_status: 'unknown', usage: [] }), '等待服务返回用量');
  assert.equal(display.templateParseUsage({ usage: [{ total_tokens: 3903 }] }), '已报告 3,903 tokens');
  assert.equal(display.templateParseUsage({ usage: [{ total_tokens: 200 }, {}] }), '已报告至少 200 tokens，部分用量待核实');
  assert.equal(display.templateParseUsage({ usage: [{ total_tokens: -1 }, { total_tokens: '200' }] }), '等待服务返回用量');
});

test('stage progress comes from server state, with elapsed time and no invented recognition percent', () => {
  const start = '2026-10-09T10:42:00Z';
  const base = { created_at: start, updated_at: '2026-10-09T10:42:40Z', status: 'RUNNING', stage: 'parsing' };
  assert.equal(display.templateParseProgress(base, Date.parse('2026-10-09T10:44:03Z')).index, 2);
  assert.equal(display.templateParseProgress(base, Date.parse('2026-10-09T10:44:03Z')).elapsed, '2 分 3 秒');
  const failed = display.templateParseProgress({ ...base, status: 'FAILED', stage: 'failed' }, Date.parse('2026-10-09T11:44:03Z'));
  assert.equal(failed.active, false); assert.equal(failed.seconds, 40); assert.equal(failed.index, null);
  assert.equal(display.templateParseProgress({ ...base, status: 'COMPLETED' }).index, 4);
  assert.equal(display.templateParseProgress({ ...base, stage: 'unknown' }).index, null);
  assert.equal(display.templateParseProgress(null).seconds, null);
});
