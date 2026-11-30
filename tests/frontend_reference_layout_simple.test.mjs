import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const requireWeb = createRequire(new URL('../apps/web/package.json', import.meta.url));
const React = requireWeb('react');
const { renderToStaticMarkup } = requireWeb('react-dom/server');
const source = readFileSync(new URL('../apps/web/src/pages/conversation/ReferenceLayoutCard.tsx', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022,
} }).outputText;
const exports = {};
new Function('require', 'exports', code)(requireWeb, exports);
const render = (status, extra = {}) => renderToStaticMarkup(React.createElement(exports.ReferenceLayoutCard, {
  snapshot: { session_id: 's', files: [], reference_layout: { template_id: 't', status,
    issues: Array.from({ length: 100 }, () => ({ code: 'DOCX_BLOCK_UNLOCATED', message: 'DOCX正文块无法唯一锚定到渲染页文字框。' })),
    layout: { pages: [{ elements: [{ id: 'docx-node-1', bbox: { x: 1, y: 2, width: 3, height: 4 } }] }] }, ...extra } },
  busy: false, onPrepare: async () => {}, onRender: async () => {}, onAdaptOverflow: async () => {},
}));
for (const status of ['REVIEW_REQUIRED', 'STALE', 'FAILED', 'PREPARING', 'LOCKED', 'RENDERED']) {
  const html = render(status);
  assert.doesNotMatch(html, /<input|<select|<iframe|锚定|docx-node|逐区域|锁定此版式|原识别置信度/);
}
assert.match(render('REVIEW_REQUIRED'), /暂不能按原版式出卷/);
assert.doesNotMatch(render('REVIEW_REQUIRED'), /<button|已准备好|已按参考版式/);
assert.match(render('FAILED'), /重新处理版式/);
assert.match(render('LOCKED'), /生成排版文件/);
assert.match(render('LOCKED', { fit_report: { overflow: [{ question_id: 'q1' }] } }), /自动调整超出部分/);
assert.doesNotMatch(render('LOCKED', { fit_report: { overflow: [{ question_id: 'q1' }] }, adaptation: { status: 'RECONCILING' } }), /自动调整超出部分/);
console.log('PASS: internal diagnostics and coordinate controls absent; failures and existing output actions preserved');
