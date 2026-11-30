import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const exports = {};
const code = ts.transpileModule(readFileSync(new URL('../apps/web/src/pages/conversation/resolveAttachment.ts', import.meta.url), 'utf8'),
  { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
new Function('exports', code)(exports);
const old = { id: 'old', name: '参考卷.pdf', template_id: 'old-template', structure_status: 'FAILED', download_url: '/old' };
const current = { id: 'new', name: old.name, template_id: 'new-template', structure_status: 'PARSING', download_url: '/new' };
const snapshot = { files: [old, current] };
const resolve = att => exports.resolveAttachment(att, 0, snapshot);

test('same-name reupload resolves exact ID and retains current status and download', () => {
  assert.equal(resolve({ asset_id: 'new', name: old.name }), current);
  assert.equal(resolve({ asset_id: 'old', name: old.name }), old);
  assert.equal(resolve({ id: 'new', name: old.name }), current);
});
test('explicit missing ID never falls back to a file sharing its name', () => {
  const file = resolve({ asset_id: 'missing', name: old.name });
  assert.equal(file.id, 'missing');
  assert.equal(file.status, 'PENDING');
  assert.equal(file.download_url, undefined);
  assert.equal(file.template_id, undefined);
});
test('name-only legacy reference requires a unique registration', () => {
  assert.equal(resolve({ name: old.name }).status, 'PENDING');
  assert.equal(exports.resolveAttachment({ name: old.name }, 0, { files: [current] }), current);
  assert.equal(resolve({}).status, 'PENDING');
});
