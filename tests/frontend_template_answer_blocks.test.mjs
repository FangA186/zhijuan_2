import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness } from './frontend_setup_harness.mjs';

const api = {
  getTemplateAnswers: async () => ({ draft_version: 4, answers: [{ question_id: 'q1', source_ids: [], blocks: [
    { id: 'answer-image', type: 'image', origin: 'source', asset_id: 'asset-answer', text: '图示答案', source_anchor: null },
    { id: 'answer-table', type: 'table', origin: 'source', rows: [['步骤', '结果']], source_anchor: null },
    { id: 'answer-math', type: 'math', origin: 'source', text: '\\frac{1}{2}', source_anchor: null },
  ] }], unclassified: [{ source_id: 'source-unclassified-image', kind: 'image', asset_id: 'asset-unclassified', text: '扫描整页，可能含答案',
    source_anchor: { asset_id: 'source-pdf', page: 2 } }] }),
  templateAssetUrl: (_templateId, assetId) => `/assets/${assetId}`,
  resolveTemplateUrl: url => url,
};

function collect(node, type, result = []) {
  if (Array.isArray(node)) node.forEach(item => collect(item, type, result));
  else if (node && typeof node === 'object') {
    if (node.type === type) result.push(node);
    collect(node.props?.children, type, result);
  }
  return result;
}

test('private answers render image, table, and latex blocks with the draft asset URLs', async () => {
  let updated;
  const review = setupHarness('pages/foolproof-setup/wizard/TemplateSourceReview.tsx', 'TemplateSourceReview', {
    '../../../lib/api': { api }, './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
  }, {
    document: { template_id: 't1', sections: [], unresolved: [{ id: 'issue-image', kind: 'unclassified_source', source_ids: ['source-unclassified-image'], reason: '待核对整页图像' }],
      source_handling: [], document: { id: 'doc', blocks: [], source_ids: [] } },
    draftVersion: 4, assetUrls: { 'asset-answer': '/secured/answer-image', 'asset-unclassified': '/secured/unclassified-image' }, onChange(value) { updated = value; }, onLocate() {},
  });
  const toggle = review.find(review.render(), 'button');
  await toggle.props.onClick();
  const blocks = collect(review.render(), 'TemplateEditorBlock');
  assert.deepEqual(blocks.map(item => item.props.block.type), ['image', 'table', 'math']);
  assert.ok(blocks.every(item => item.props.disabled));
  assert.equal(blocks[0].props.assetUrls['asset-answer'], '/secured/answer-image');
  assert.equal(blocks[2].props.block.text, '\\frac{1}{2}');
  const tree = review.render();
  assert.match(JSON.stringify(tree), /原件图像可能包含整页答案/);
  assert.equal(collect(tree, 'img').find(item => item.props.src === '/secured/unclassified-image')?.props.alt, '扫描整页，可能含答案');
  const buttons = collect(tree, 'button');
  buttons.find(item => JSON.stringify(item.props.children).includes('作为试卷内容')).props.onClick();
  assert.equal(updated.document.blocks[0].type, 'image');
  assert.equal(updated.document.blocks[0].asset_id, 'asset-unclassified');
  assert.deepEqual(updated.source_handling[0], { source_id: 'source-unclassified-image', disposition: 'document', node_id: 'doc', reason: null, teacher_acknowledged: false });
});

test('shared read-only content renderer uses secured image URLs, table cells, and latex formula', () => {
  const renderBlock = block => setupHarness('pages/foolproof-setup/wizard/TemplateEditorBlock.tsx', 'TemplateEditorBlock', {
    '../../../lib/api': { api }, '../../../lib/math': { MathRenderer: 'MathRenderer' },
  }, { block, templateId: 't1', assetUrls: { 'asset-answer': '/secured/answer-image' }, disabled: true, onChange() {}, onSource() {}, onComposition() {} }).render();
  const image = renderBlock({ id: 'image', type: 'image', origin: 'source', asset_id: 'asset-answer', text: '答案图', source_anchor: null });
  assert.equal(collect(image, 'img')[0].props.src, '/secured/answer-image');
  assert.equal(collect(image, 'img')[0].props.alt, '答案图');
  const table = renderBlock({ id: 'table', type: 'table', origin: 'source', rows: [['解法']], source_anchor: null });
  assert.equal(collect(table, 'td')[0].props.children[0], '解法');
  const math = renderBlock({ id: 'math', type: 'math', origin: 'source', text: '\\frac{1}{2}', source_anchor: null });
  assert.equal(collect(math, 'MathRenderer')[0].props.content[0].latex, '\\frac{1}{2}');
});
