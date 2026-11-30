import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const requireWeb = createRequire(new URL('../apps/web/package.json', import.meta.url));
const babel = requireWeb('@babel/core');
const refresh = requireWeb('react-refresh/babel');
test('changing textbook hook implementation forces fresh hook slots for consuming components', () => {
  const source = readFileSync('apps/web/src/pages/conversation/useTextbookSelection.ts', 'utf8');
  const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.ESNext, removeComments: false } }).outputText;
  const built = babel.transformSync(js, { babelrc: false, configFile: false, plugins: [refresh] }).code;
  assert.match(built, /_s\(useTextbookSelection,[\s\S]*?, true\)/);
});
