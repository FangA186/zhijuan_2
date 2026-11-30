import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const webRequire = createRequire(new URL('../apps/web/package.json', import.meta.url));
const React = webRequire('react');
const { renderToStaticMarkup } = webRequire('react-dom/server');
const source = readFileSync(new URL('../apps/web/src/pages/conversation/GenerationLiveFeed.tsx', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX,
} }).outputText;
const exports = {};
new Function('require', 'exports', code)(name => name === '../../lib/math'
  ? { MathRenderer: ({ content }) => React.createElement('span', null,
    content.map(block => block.text || block.latex || '').join('')) }
  : webRequire(name), exports);

function render(item) {
  return renderToStaticMarkup(React.createElement(exports.GenerationLiveFeed, { snapshot: {
    generation_display: { completed: [item], failed_numbers: [15], stream: null },
  } }));
}
const question = { local_id: 'q1', prompt: [{ type: 'text', text: '完整题干'.repeat(250) }],
  options: [{ id: 'A', content: [{ type: 'text', text: '完整选项A' }] }], children: [] };

test('expanded details contain full long prompt, options, shared material and verified image', () => {
  const image = 'data:image/png;base64,aW1hZ2U=';
  const output = render({ number: 1, slot_id: 's', excerpt: '摘要', review_required: true,
    question: { ...question, prompt: [...question.prompt, { type: 'asset', asset_id: 'a', alt: '公共图' }] },
    context: [{ ...question, local_id: 'parent', prompt: [{ type: 'text', text: '共用完整材料' }], options: [] }],
    public_asset_previews: { a: image }, private: { answer: 'PRIVATE_ANSWER' },
  });
  assert.ok(output.includes('完整题干'.repeat(250)));
  assert.ok(output.includes('完整选项A'));
  assert.ok(output.includes('共用完整材料'));
  assert.ok(output.includes(`src="${image}"`));
  assert.ok(output.includes('第1题完整公开题面'));
  assert.ok(output.includes('第15题待修复'));
  assert.ok(!output.includes('PRIVATE_ANSWER'));
  assert.ok(!output.includes('/exams/current/assets/'));
});

test('legacy summaries remain readable and unverified image URLs never render', () => {
  assert.ok(render({ number: 1, slot_id: 's', excerpt: '旧版题目片段' }).includes('旧版题目片段'));
  const output = render({ number: 1, slot_id: 's', excerpt: '摘要',
    question: { ...question, prompt: [{ type: 'asset', asset_id: 'a', alt: '图示标签' }] },
    public_asset_previews: { a: 'https://untrusted.example/private.svg' },
  });
  assert.ok(output.includes('公开图示暂不可预览'));
  assert.ok(!output.includes('untrusted.example'));
  assert.ok(!output.includes('<img'));
});
