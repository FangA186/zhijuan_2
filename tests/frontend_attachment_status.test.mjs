import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const exports = {};
const source = readFileSync(new URL('../apps/web/src/pages/conversation/attachmentStatus.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText;
new Function('require', 'exports', code)(() => ({ matchesStructure: (file, structure) =>
  Boolean(structure && file.template_id === structure.template_id) }), exports);
const file = { id: 'source', kind: 'original', status: 'READY', template_id: 'new' };
const label = (changes = {}, snapshot = null) => exports.attachmentStatus({ ...file, ...changes }, snapshot);

test('saved source never claims parsed or generation ready', () => {
  assert.equal(label(), '原卷已接收 · 等待结构提取');
  assert.equal(label({}, { structure: { template_id: 'old' } }), '原卷已接收 · 等待结构提取');
});
test('source structure lifecycle takes precedence over saved file readiness', () => {
  for (const [structure_status, expected] of Object.entries({ PARSING: '结构提取中',
    RECONCILING: '结构解析结果待核对', FAILED: '结构提取失败', READY: '结构已提取 · 待确认出卷条件' })) {
    assert.equal(label({ structure_status }), expected);
  }
  assert.equal(label({}, { structure: { template_id: 'new' } }), '结构已提取 · 待确认出卷条件');
});
test('generated file readiness does not claim reference parsing or generation eligibility', () => {
  assert.equal(label({ kind: 'generated' }), '文件已就绪');
  assert.equal(label({ kind: 'generated', status: 'PENDING' }), '文件生成中');
  assert.equal(label({ status: 'FAILED' }), '文件处理失败');
});

test('supplementary original reports only storage, independent of main structure failure', () => {
  assert.equal(label({ source_purpose: 'supplementary', structure_status: 'FAILED' }), '补充资料已保存');
  assert.equal(label({ source_purpose: 'supplementary', status: 'PENDING' }), '补充资料保存中');
  assert.equal(label({ source_purpose: 'supplementary', status: 'FAILED' }), '文件处理失败');
});
