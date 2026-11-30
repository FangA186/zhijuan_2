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
const { ExamEditorEvidence } = await vite.ssrLoadModule('/src/pages/exam-editor/ExamEditorEvidence.tsx');
const { ReviewChecklist } = await vite.ssrLoadModule('/src/pages/review/ReviewChecklist.tsx');
const candidate = { public: { local_id: 'q01', score_x100: 100, prompt: [], children: [] }, private: { answers: [] } };
const render = (validation, activeTab = 'blind_solve') => renderToStaticMarkup(React.createElement(ExamEditorEvidence,
  { candidate, validation, activeTab, onTabChange() {} }));
const legacy = { is_same_model: true, match_reference: true, derived_answer: 'LEGACY_STALE_ANSWER', steps: [], duration_ms: 120 };

test('null or missing canonical evidence is visible and never crashes or falls back to old evidence', () => {
  for (const validation of [null, { blind_evidence: null }, {}, { blind_evidence: null, blind_solve: legacy }]) {
    const html = render(validation);
    assert.match(html, /未重新盲解|证据缺失/);
    assert.doesNotMatch(html, /LEGACY_STALE_ANSWER|验算完全一致|独立推理隔离/);
  }
});

test('canonical group evidence displays child comparisons without inventing answer or duration', () => {
  const html = render({ blind_evidence: { model_id: 'reported-model', is_same_model: true, match_reference: null,
    children: [{ local_question_id: 'q03_1', match_reference: true }, { local_question_id: 'q03_2', match_reference: null }] } });
  assert.match(html, /reported-model/);
  assert.match(html, /同模型/);
  assert.match(html, /q03_1/);
  assert.match(html, /比对一致/);
  assert.match(html, /比对未知/);
  assert.match(html, /耗时未报告/);
  assert.match(html, /未提供推导答案/);
  assert.doesNotMatch(html, /0 ms|验算完全一致|双重验算|独立推理隔离/);
});

test('canonical single evidence shows supplied answer and steps but a zero default is no measured duration', () => {
  const html = render({ blind_evidence: { model_id: 'actual-model', match_reference: false,
    derived_answer: 'provided-answer', duration_ms: 0, steps: [{ step_number: 1, description: 'short verifiable step' }] } });
  assert.match(html, /provided-answer/);
  assert.match(html, /short verifiable step/);
  assert.match(html, /存在分歧/);
  assert.match(html, /耗时未报告/);
  assert.doesNotMatch(html, /0 ms|双重验算/);
});

test('legacy mock evidence is clearly identified as simulation and does not claim genuine verification', () => {
  const html = render({ blind_solve: legacy });
  assert.match(html, /模拟.*旧格式/);
  assert.match(html, /不计作真实盲解验收/);
  assert.match(html, /LEGACY_STALE_ANSWER/);
  assert.doesNotMatch(html, /验算完全一致|独立推理隔离/);
});

test('canonical text steps show their supplied text with list position and override legacy description', () => {
  const html = render({ blind_evidence: { steps: [
    { text: 'Context: reported context', description: 'STALE_LEGACY_STEP' },
    { text: 'Choices: reported choice' }, { text: 'Inference: reported inference' }, { text: 'Conclusion: reported conclusion' },
  ] } });
  for (const text of ['Context: reported context', 'Choices: reported choice', 'Inference: reported inference', 'Conclusion: reported conclusion']) {
    assert.match(html, new RegExp(text));
  }
  assert.match(html, /第 1 条/);
  assert.match(html, /第 4 条/);
  assert.doesNotMatch(html, /STALE_LEGACY_STEP/);
});

test('canonical rule evidence summary renders in editor and review list', () => {
  const validation = { rule_checks: [{ rule_id: 'EDIT', name: 'EDIT', status: 'REVIEW',
    evidence_summary: 'canonical-current-version-summary', detail: 'legacy-old-detail' }], content_hash: 'hash' };
  const editor = render(validation, 'evidence');
  assert.match(editor, /canonical-current-version-summary/);
  assert.doesNotMatch(editor, /legacy-old-detail/);
  const review = renderToStaticMarkup(React.createElement(ReviewChecklist, { candidates: [candidate],
    validationRecords: { q01: validation }, adjudications: {}, reviewReason: {}, reviewerName: '教师' }));
  assert.match(review, /canonical-current-version-summary/);
  assert.doesNotMatch(review, /legacy-old-detail/);
});
