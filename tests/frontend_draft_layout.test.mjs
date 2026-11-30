import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const code = ts.transpileModule(readFileSync(resolve('apps/web/src/lib/draftLayout.ts'), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const exports = {};
new Function('exports', code)(exports);
const { draftLayoutSummary } = exports;

function referenceSpec() {
  return { layout_preferences: {
    source: 'reference_major_layout_v1', paper_size: 'A4', columns: 2, layout_status: 'READY',
    layout_profile: { schema_version: 1, strategy: 'reference_major_layout_v1', status: 'READY', source: {},
      sections: [{ index: 1, page_size_mm: { width: 375.06, height: 260 }, orientation: 'landscape',
        native_columns: 2, margins_pt: null }],
      tables: [{ index: 1, grid_columns: 11, rows: 2, merged_cells: false }],
      textboxes_count: 4, fonts: { referenced: [], needs_substitution: ['Arial Unicode MS'] },
      unknown_fields: [], layout_hash: 'abc', created_at: 'x' } } };
}

test('reference layout summary shows orientation, columns, size and font substitution', () => {
  const summary = draftLayoutSummary(referenceSpec());
  assert.equal(summary.label, '参考卷版式来源 · 横向 · 2 栏');
  assert.match(summary.detail, /375×260mm/);
  assert.match(summary.detail, /Arial Unicode MS/);
  assert.equal(summary.status, 'READY');
});

test('standard layout is labelled standard and never claims identification', () => {
  const summary = draftLayoutSummary({ layout_preferences: { source: 'standard_draft_v1', paper_size: 'A4',
    columns: 1, layout_status: 'STANDARD_SELECTED', reference_notes: ['无参考卷模板'] } });
  assert.equal(summary.label, '标准排版');
  assert.equal(summary.status, 'STANDARD_SELECTED');
});

test('unknown reference geometry is not described as identified', () => {
  const spec = referenceSpec();
  spec.layout_preferences.layout_status = 'NOT_DETERMINED';
  spec.layout_preferences.layout_profile.sections = [{ index: 1, page_size_mm: null, orientation: null,
    native_columns: null, margins_pt: null }];
  const summary = draftLayoutSummary(spec);
  assert.equal(summary.status, 'NOT_DETERMINED');
  assert.equal(summary.label, '参考卷版式来源');
});

test('missing preferences fall back to standard', () => {
  assert.equal(draftLayoutSummary(null).label, '标准排版预览');
  assert.equal(draftLayoutSummary({}).label, '标准排版预览');
});


test('unreadable reference never becomes selected standard layout', () => {
  for (const state of ['UNKNOWN', 'UNSUPPORTED', 'READ_FAILED']) {
    const summary = draftLayoutSummary({layout_preferences: {source: 'reference_major_layout_v1', layout_status: state}});
    assert.equal(summary.label, '参考版式待处理');
    assert.equal(summary.status, state);
  }
});

test('source typography profile does not advertise the obsolete Arial substitution', () => {
  const spec=referenceSpec();spec.layout_preferences.font_profile_version='source-font-names-v3';
  assert.match(draftLayoutSummary(spec).detail,/保留原卷声明/);
  assert.doesNotMatch(draftLayoutSummary(spec).detail,/Arial/);
});
