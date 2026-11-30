import { after, test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const requireWeb = createRequire(new URL('../apps/web/package.json', import.meta.url));
const { createServer } = await import(requireWeb.resolve('vite'));
const React = requireWeb('react');
const { renderToStaticMarkup } = requireWeb('react-dom/server');
const vite = await createServer({ root: new URL('../apps/web/', import.meta.url).pathname,
  server: { middlewareMode: true, hmr: false }, appType: 'custom' });
after(() => vite.close());
const { validationStatus } = await vite.ssrLoadModule('/src/lib/validationPresentation.ts');
const { ReviewChecklist } = await vite.ssrLoadModule('/src/pages/review/ReviewChecklist.tsx');
const candidate = { public: { local_id: 'q1', kind: 'short_answer', score_x100: 100,
  prompt: [{ type: 'text', text: '题面' }], children: [] } };
const record = decision => ({ item_id: 'q1', decision, reviewer_name: '旧教师', timestamp: '2020-01-01' });

for (const decision of ['ACCEPT', 'REJECT']) {
  test(`historical ${decision} never grants current admission and missing checks stay pending`, () => {
    const props = { candidates: [candidate], validationRecords: {}, adjudications: { q1: record(decision) },
      reviewerName: '教师', onReviewerNameChange() {}, reviewReason: {}, onReviewReasonChange() {}, onAdjudicate() {} };
    const html = renderToStaticMarkup(React.createElement(ReviewChecklist, props));
    assert.match(html, /历史裁决未核验/);
    assert.match(html, /不代表当前版本准入/);
    assert.match(html, /尚未接收到受信服务的质检结果/);
    assert.doesNotMatch(html, /人工裁决准入/);
    const review = renderToStaticMarkup(React.createElement(ReviewChecklist, { ...props,
      validationRecords: { q1: { overall_status: 'REVIEW', rule_checks: [] } } }));
    assert.match(review, /待教师复核/);
    assert.match(review, /disabled=""[^>]*>确认准入并签名/);
  });
}

test('review metrics retain REVIEW despite historical records and both action handlers cannot call APIs', () => {
  let calls = 0;
  const api = { submitAdjudication() { calls++; }, publishExam() { calls++; } };
  const initial = [[candidate], { q1: { overall_status: 'REVIEW' } }, { q1: record('ACCEPT') }];
  let cursor = 0;
  const stubReact = { createElement: (type, props, ...children) => ({ type, props: { ...props, children } }),
    useEffect() {}, useState(value) { const slot = cursor++; return [initial[slot] ?? value, () => {}]; } };
  const source = readFileSync(new URL('../apps/web/src/pages/Review.tsx', import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React } }).outputText;
  const exports = {};
  const require = name => {
    if (name === 'react') return { ...stubReact, default: stubReact };
    if (name === '../lib/validationPresentation') return { validationStatus };
    if (name === '../lib/api') return { api };
    if (name === '../lib/scoring') return { validateScoreBalance: () => ({ isBalanced: true }), formatScoreX100: () => '1' };
    if (name === 'lucide-react') return {};
    const component = name.split('/').at(-1);
    return { [component]: component };
  };
  new Function('require', 'exports', code)(require, exports);
  const tree = exports.Review({ spec: { sections: [], total_score_x100: 100 } });
  const nodes = [];
  const collect = node => {
    if (!node || typeof node !== 'object') return;
    nodes.push(node);
    (node.props?.children || []).flat(Infinity).forEach(collect);
  };
  collect(tree);
  assert.equal(nodes.find(node => node.props?.label === '智能质检通过').props.value, '0 道');
  assert.equal(nodes.find(node => node.props?.label === '待人工复核').props.value, '1 道');
  const publish = nodes.find(node => node.type === 'button');
  assert.equal(publish.props.disabled, true);
  publish.props.onClick();
  nodes.find(node => node.type === 'ReviewChecklist').props.onAdjudicate('q1', 'ACCEPT');
  assert.equal(calls, 0);
});
