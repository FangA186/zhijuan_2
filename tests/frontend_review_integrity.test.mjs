import { after, test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const requireWeb = createRequire(new URL('../apps/web/package.json', import.meta.url));
const { createServer } = await import(requireWeb.resolve('vite'));
const React = requireWeb('react');
const { renderToStaticMarkup } = requireWeb('react-dom/server');
const vite = await createServer({ root: new URL('../apps/web/', import.meta.url).pathname,
  server: { middlewareMode: true, hmr: false }, appType: 'custom' });
after(() => vite.close());
const { ReviewIntegrity } = await vite.ssrLoadModule('/src/pages/review/ReviewIntegrity.tsx');
const { ReviewChecklist } = await vite.ssrLoadModule('/src/pages/review/ReviewChecklist.tsx');

test('integrity panel without evidence claims neither a frozen content hash nor a print preflight pass', () => {
  const html = renderToStaticMarkup(React.createElement(ReviewIntegrity));
  assert.doesNotMatch(html, /✓|已固化防篡改|预检 A4 双栏|sha256:[a-f0-9]/);
  assert.match(html, /未验证/);
  assert.match(html, /未取得.*指纹/);
  assert.match(html, /尚无.*PDF/);
});

test('review material group score is the recursive sum of leaf scores', () => {
  const leaf = (local_id, score_x100) => ({ local_id, kind: 'short_answer', score_x100, children: [], prompt: [] });
  const candidate = { public: { local_id: 'q01', kind: 'material_group', score_x100: 0,
    prompt: [], children: [leaf('q01_1', 100), { ...leaf('q01_2', 0), children: [leaf('nested', 200)] }] } };
  const html = renderToStaticMarkup(React.createElement(ReviewChecklist, { candidates: [candidate],
    validationRecords: {}, adjudications: {}, reviewReason: {}, reviewerName: '教师' }));
  assert.match(html, /q01 \(3分\)/);
  assert.doesNotMatch(html, /q01 \(0分\)/);
});
