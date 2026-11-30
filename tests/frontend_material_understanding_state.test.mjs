import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const file = new URL('../apps/web/src/pages/conversation/preparationState.ts', import.meta.url);
const source = readFileSync(file, 'utf8');
const output = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
const exports = {};
new Function('require', 'exports', output)(() => ({}), exports);
const base = { messages: [], files: [], structure: null, mineru_outline: null };
const understanding = (status, stale = false) => ({ status, stale });
assert.equal(exports.preparationState({ ...base, material_understanding: understanding('COMPLETED') }).ready, true);
assert.equal(exports.preparationState({ ...base, material_understanding: understanding('COMPLETED', true) }).ready, false);
for (const status of ['QUEUED', 'RUNNING', 'RECONCILING']) assert.equal(exports.preparationState({ ...base, material_understanding: understanding(status) }).pending, true);
for (const status of ['FAILED', 'STALE']) assert.equal(exports.preparationState({ ...base, material_understanding: understanding(status) }).unsuccessful, true);
console.log('PASS: material understanding state gates advancement and never falls back to legacy readiness');

assert.equal(exports.preparationState({...base,material_understanding:understanding("PENDING",true)}).canSubmit,true);
assert.equal(exports.preparationState({...base,material_understanding:understanding("RECONCILING")}).canSubmit,false);
