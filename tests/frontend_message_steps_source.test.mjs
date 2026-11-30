import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const exports = {};
const source = readFileSync(new URL('../apps/web/src/pages/conversation/messageSteps.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText;
new Function('require', 'exports', code)(() => ({ attachmentStatus: () => 'saved',
  referenceLayoutStatus: () => 'review' }), exports);

test('mixed upload status names the structural source regardless of supplementary ordering', () => {
  const main = { kind: 'original', name: '原卷.pdf', source_purpose: 'template', template_id: 't' };
  const aux = { kind: 'original', name: '要求.jpg', source_purpose: 'supplementary', template_id: 't' };
  for (const files of [[main, aux], [aux, main]]) {
    const steps = exports.buildMessageSteps({ files, structure: { template_id: 't', sections: [] } }, 'm', 'm');
    assert.equal(steps[0].label, '原卷与结构状态：原卷.pdf');
  }
});

test('a newer unrelated original cannot label the currently displayed structure', () => {
  const files = [{ kind: 'original', name: '当前卷.docx', template_id: 'current' },
    { kind: 'original', name: '另一卷.docx', template_id: 'other' }];
  const steps = exports.buildMessageSteps({ files, structure: { template_id: 'current', sections: [] } }, 'm', 'm');
  assert.equal(steps[0].label, '原卷与结构状态：当前卷.docx');
});
