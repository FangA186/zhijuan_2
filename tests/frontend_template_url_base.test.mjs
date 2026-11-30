import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const source = readFileSync(new URL('../apps/web/src/lib/apiRegionalTemplates.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
const module = {};
new Function('require', 'exports', code)(() => ({ ApiExamFiles: class {} }), module);

test('all reference preview URLs support the relative same-origin API base and the old absolute API base', t => {
  const previous = globalThis.window;
  globalThis.window = { location: { origin: 'http://127.0.0.1:3002' } };
  t.after(() => { if (previous === undefined) delete globalThis.window; else globalThis.window = previous; });
  const api = new module.ApiRegionalTemplates();
  api.baseUrl = '/v1';
  const path = '/v1/exams/templates/t/assets/a';
  assert.equal(api.resolveTemplateUrl(path), 'http://127.0.0.1:3002'+path);
  assert.equal(api.resolveTemplateUrl(api.templateAssetUrl('t', 'a')), 'http://127.0.0.1:3002'+path+'?download=0');
  assert.equal(api.resolveTemplateUrl(api.templatePageUrl('t','a',1)), 'http://127.0.0.1:3002'+path+'/pages/1');
  api.baseUrl = 'http://127.0.0.1:8018/v1';
  assert.equal(api.resolveTemplateUrl(path), 'http://127.0.0.1:8018'+path);
  assert.equal(api.resolveTemplateUrl('http://127.0.0.1:8018'+path), 'http://127.0.0.1:8018'+path);
});
