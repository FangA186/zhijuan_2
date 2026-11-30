import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const exports = {};
const code = ts.transpileModule(readFileSync(new URL('../apps/web/src/pages/conversation/ProcessingStages.tsx', import.meta.url), 'utf8'),
  { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText;
const jsx = (type, props) => ({ type, props });
new Function('require', 'exports', code)(() => ({ jsx, jsxs: jsx }), exports);
const text = node => Array.isArray(node) ? node.map(text).join('') : node && typeof node === 'object'
  ? text(node.props?.children) : node == null ? '' : String(node);
const render = stages => text(exports.ProcessingStages({ snapshot: { files: [{}], structure: {}, processing_stages: stages } }));

test('a binding failure retains structure without claiming a finished paper', () => {
  const output = render({ structure: { status: 'VALIDATED', retained: true }, binding: { status: 'FAILED' },
    confirmation: { status: 'NEEDS_CONFIRMATION' }, upstream: { status: 'COMPLETED' } });
  assert.match(output, /已保存通过校验的结构/);
  assert.match(output, /版式绑定未通过校验/);
  assert.match(output, /要求确认待确认/);
  assert.doesNotMatch(output, /成卷已生成|100%/);
});

test('unknown output is distinct and never invents saved structure', () => {
  const output = render({ structure: { status: 'PENDING', retained: false }, binding: { status: 'PENDING' },
    confirmation: { status: 'PENDING' }, upstream: { status: 'UNKNOWN' } });
  assert.match(output, /结果未知/);
  assert.doesNotMatch(output, /已保存通过校验的结构|已返回完整结果/);
});
