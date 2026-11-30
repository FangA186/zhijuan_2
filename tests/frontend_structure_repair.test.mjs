import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const exports = {};
const source = readFileSync(new URL('../apps/web/src/pages/conversation/StructureRepairAction.tsx', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS,
  target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText;
new Function('require', 'exports', code)(() => ({ jsx: (type, props) => ({ type, props }),
  jsxs: (type, props) => ({ type, props }) }), exports);
const snapshot = { task: { id: 'parent', status: 'FAILED' }, structure_repair: {
  eligible: true, attempted: false, parent_job_id: 'parent', reason: '' } };

test('repair requires trusted eligibility and exact failed parent, never unknown or repeated', () => {
  assert.equal(exports.canRepairStructure(snapshot), true);
  for (const status of ['RECONCILING', 'RUNNING', 'QUEUED', 'COMPLETED', 'PAUSED']) {
    assert.equal(exports.canRepairStructure({ ...snapshot, task: { id: 'parent', status } }), false);
  }
  assert.equal(exports.canRepairStructure(snapshot, true), false);
  assert.equal(exports.canRepairStructure(snapshot, false, 'parent'), false);
  assert.equal(exports.canRepairStructure({ ...snapshot, task: { id: 'stale', status: 'FAILED' } }), false);
  for (const change of [{ eligible: false }, { attempted: true }]) {
    assert.equal(exports.canRepairStructure({ ...snapshot, structure_repair: { ...snapshot.structure_repair, ...change } }), false);
  }
});
test('button discloses model cost and respects disable guard when invoked', () => {
  const tree = exports.StructureRepairAction({ snapshot, busy: true, onRepair: () => { throw Error('must not run'); } });
  const row = tree.props.children[1];
  const button = row.props.children[0];
  assert.equal(button.props.disabled, true);
  button.props.onClick();
  assert.match(JSON.stringify(tree), /调用模型/);
  assert.match(JSON.stringify(tree), /不生成答案/);
  assert.equal(exports.StructureRepairAction({ snapshot: null, onRepair() {} }), null);
});
test('a repeated attempt needs explicit server approval and still rejects unknown status', () => {
  const approved = { ...snapshot, structure_repair: { ...snapshot.structure_repair,
    attempted: true, repeat_authorized: true } };
  assert.equal(exports.canRepairStructure(approved), true);
  assert.equal(exports.canRepairStructure({ ...approved, task: { id: 'parent', status: 'RECONCILING' } }), false);
});
test('repair API sends version and idempotency headers with no generation body', () => {
  const source = readFileSync(new URL('../apps/web/src/lib/apiWorkbench.ts', import.meta.url), 'utf8');
  assert.match(source, /structure-repair/);
  assert.match(source, /'If-Match': String\(version\), 'Idempotency-Key': key/);
});
