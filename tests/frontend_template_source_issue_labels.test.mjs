import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness } from './frontend_setup_harness.mjs';

function collect(node, type, result = []) {
  if (Array.isArray(node)) node.forEach(child => collect(child, type, result));
  else if (node && typeof node === 'object') {
    if (node.type === type) result.push(node);
    collect(node.props?.children, type, result);
  }
  return result;
}

test('field issues show teacher-facing locations instead of internal node and field IDs', () => {
  const document = { template_id: 't1', document: { id: 'document-id', blocks: [], source_ids: [] },
    sections: [{ id: 'section-1', title: '一、基础', materials: [], blocks: [], questions: [] },
      { id: 'section-2', title: '二、阅读', materials: [], blocks: [], questions: [
        { id: 'q10', number_label: '10.', blocks: [], options: [], children: [
          { id: 'q10_1', number_label: '(1)', blocks: [], options: [], children: [] },
        ] },
      ] }], source_handling: [], unresolved: [
      { id: 'issue-section', kind: 'field', field: 'title', node_id: 'section-2', reason: '字段待核对', source_ids: [] },
      { id: 'issue-question', kind: 'field', field: 'score_x100', node_id: 'q10', reason: '字段待核对', source_ids: [] },
      { id: 'issue-child', kind: 'field', field: 'question_kind', node_id: 'q10_1', reason: '字段待核对', source_ids: [] },
      { id: 'issue-document', kind: 'field', field: 'duration_minutes', node_id: 'document-id', reason: '字段待核对', source_ids: [] },
      { id: 'issue-deleted', kind: 'field', field: 'score_x100', node_id: 'deleted-question-id', reason: '字段待核对', source_ids: [] },
    ] };
  const review = setupHarness('pages/foolproof-setup/wizard/TemplateSourceReview.tsx', 'TemplateSourceReview', {
    '../../../lib/api': { api: { getTemplateAnswers: async () => ({ draft_version: 1, answers: [], unclassified: [] }) } },
    './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
  }, { document, draftVersion: 1, assetUrls: {}, onChange() {}, onLocate() {} });
  const visible = collect(review.render(), 'p').flatMap(item => item.props.children).flat(Infinity).join(' ');
  assert.match(visible, /第2大题 · 标题/);
  assert.match(visible, /第10题 · 分值/);
  assert.match(visible, /第10题 \(1\) · 题型/);
  assert.match(visible, /卷面 · 考试时长/);
  assert.match(visible, /原卷结构 · 分值/);
  for (const hidden of ['section-2', 'q10_1', 'document-id', 'deleted-question-id', 'score_x100', 'duration_minutes', 'question_kind']) {
    assert.equal(visible.includes(hidden), false, `internal value ${hidden} must not be displayed`);
  }
});
