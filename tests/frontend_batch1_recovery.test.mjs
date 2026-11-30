import test from 'node:test';
import assert from 'node:assert/strict';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';

const { preparationState } = loadMentionModule('preparationState');
const { finalizeState } = loadMentionModule('finalizeState');

test('preparationState unlocks PARTIAL and MANUAL_OVERRIDE and tracks unreadable files', () => {
  const base = {
    curriculum_selection: { textbooks: [{ material_id: 'm1', title: '语文' }] },
    messages: [],
    files: [
      { id: 'f1', kind: 'original', status: 'READY' },
      { id: 'f2', kind: 'original', status: 'READY' },
    ],
    structure: null,
    mineru_outline: null,
  };
  const partial = preparationState({
    ...base,
    material_understanding: {
      status: 'PARTIAL',
      stale: false,
      source_status: [
        { source_id: 'f1', status: 'read', message: null },
        { source_id: 'f2', status: 'unreadable', message: '坏文件' },
      ],
    },
  });
  assert.equal(partial.ready, true);
  assert.deepEqual(partial.unreadableFiles, ['f2']);

  const manual = preparationState({
    ...base,
    material_understanding: { status: 'MANUAL_OVERRIDE', stale: false, source_status: [] },
  });
  assert.equal(manual.ready, true);

  const failed = preparationState({
    ...base,
    material_understanding: {
      status: 'FAILED',
      stale: false,
      source_status: [{ source_id: 'f2', status: 'unreadable', message: '损坏' }],
    },
  });
  assert.equal(failed.ready, false);
  assert.equal(failed.canManualContinue, true);
  assert.deepEqual(failed.unreadableFiles, ['f2']);

  const reconciling = preparationState({
    ...base,
    material_understanding: { status: 'RECONCILING', stale: false, source_status: [] },
  });
  assert.equal(reconciling.canManualContinue, false);
});

test('finalizeState separates wordReady and pdfReady on PDF failure', () => {
  const paper = {
    spec: { layout_preferences: { source: 'reference_major_layout_v1' } },
    content: { revision: 1, status: 'EDITABLE_DRAFT' },
    scoring: { items: [], revision: 1, content_revision: 1, status: 'PROPOSED', calculation: { maximum_x100: 10000, unknown_item_ids: [] } },
    layout: {
      selected: null,
      job: {
        job_id: 'l1',
        status: 'FAILED',
        teacher_confirmable: false,
        renderer_current: true,
        input_current: true,
        content_revision: 1,
        word_ready: true,
        pdf_ready: false,
        quality: { status: 'FAIL', issues: ['Word 预览已生成，PDF 转换失败：timeout'] },
        previews: [{ format: 'docx', url: '/preview/0' }],
      },
    },
    confirmations: [],
    artifacts: [],
    reviews: [],
  };
  const state = finalizeState(paper);
  assert.equal(state.wordReady, true);
  assert.equal(state.pdfReady, false);
  assert.equal(state.prepared, false);
  assert.match(state.layoutReason, /Word 预览已生成，PDF 转换未完成/);
});
