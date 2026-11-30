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
const { ruleCheckStatus, validationStatus } = await vite.ssrLoadModule('/src/lib/validationPresentation.ts');
const { ReviewChecklist } = await vite.ssrLoadModule('/src/pages/review/ReviewChecklist.tsx');
test('skipped and unknown checks cannot aggregate into PASS', () => {
  for (const rule of [{ status: 'REVIEW', execution_status: 'NOT_RUN' },
    { status: 'PASS', execution_status: 'NOT_RUN' }, { status: 'UNKNOWN' }, { status: 'PASS', execution_status: 'UNKNOWN' }]) {
    assert.equal(ruleCheckStatus(rule), 'REVIEW');
    assert.equal(validationStatus({ overall_status: 'PASS', rule_checks: [rule] }), 'REVIEW');
  }
  assert.equal(validationStatus({ overall_status: 'PASS', rule_checks: [{ status: 'PASS' }] }), 'PASS');
  assert.equal(validationStatus(null), 'PENDING');
});
test('student answer check visibly shows unexecuted, never passed', () => {
  const html = renderToStaticMarkup(React.createElement(ReviewChecklist, {
    candidates: [{ public: { local_id: 'q1', kind: 'short_answer', score_x100: 100, children: [], prompt: [{ type: 'text', text: '题面' }] } }],
    validationRecords: { q1: { overall_status: 'REVIEW', rule_checks: [{ rule_id: 'answer', name: '答案核验',
      status: 'REVIEW', execution_status: 'NOT_RUN' }] } }, adjudications: {}, reviewerName: '教师', reviewReason: {},
    onReviewerNameChange() {}, onReviewReasonChange() {}, onAdjudicate() {} }));
  assert.match(html, /答案核验 - 未执行/);
  assert.match(html, /待教师复核/);
  assert.doesNotMatch(html, /已就绪/);
});
