import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness } from './frontend_setup_harness.mjs';

function collect(node, type, items = []) {
  if (Array.isArray(node)) node.forEach(child => collect(child, type, items));
  else if (node && typeof node === 'object') {
    if (node.type === type) items.push(node);
    collect(node.props?.children, type, items);
  }
  return items;
}

test('teacher answer headers show nested question paths or readable appendix fallbacks', async () => {
  const api = { getTemplateAnswers: async () => ({ draft_version: 1, unclassified: [], answers: [
    { question_id: 'q10_1', blocks: [], source_ids: [] },
    { question_id: 'q19_2', blocks: [], source_ids: [] },
    { question_id: 'reference:source-89', blocks: [], source_ids: ['source-89'] },
    { question_id: 'deleted-question', blocks: [], source_ids: [] },
  ] }) };
  const document = { template_id: 't1', sections: [{ id: 's1', title: '综合', questions: [
    { id: 'q10', number_label: '10.', children: [{ id: 'q10_1', number_label: '(1)', children: [] }] },
    { id: 'q19', number_label: '19.', children: [{ id: 'q19_2', number_label: '(2)', children: [] }] },
  ] }], unresolved: [], source_handling: [], document: { id: 'doc', blocks: [], source_ids: [] } };
  const review = setupHarness('pages/foolproof-setup/wizard/TemplateSourceReview.tsx', 'TemplateSourceReview', {
    '../../../lib/api': { api }, './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
  }, { document, draftVersion: 1, assetUrls: {}, onChange() {}, onLocate() {} });
  await review.find(review.render(), 'button').props.onClick();
  const labels = collect(review.render(), 'b').flatMap(node => node.props.children).flat(Infinity);
  assert.deepEqual(labels, ['10. (1)', '19. (2)', '原卷答案附录', '原卷参考答案']);
  assert.ok(!JSON.stringify(labels).includes('q10_1'));
  assert.ok(!JSON.stringify(labels).includes('source-89'));
});
