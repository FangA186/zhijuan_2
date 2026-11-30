import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { setupHarness } from './frontend_setup_harness.mjs';
import * as operations from '../apps/web/src/lib/templateDocumentOperations.ts';
import * as imageOperations from '../apps/web/src/lib/templateDocumentImageOperations.ts';
import * as sourceCoverage from '../apps/web/src/pages/foolproof-setup/wizard/templateSourceCoverage.ts';

const props = {
  document: { template_id: 't1', document: { total_score_x100: 10000 }, sections: [] }, draftVersion: 1,
  record: null, assetUrls: {}, assetDetails: {}, selected: new Set(), onSelected() {}, onChange() {}, onLocate() {}, onComposition() {},
  showOutline: false, showOriginal: false, sourceAck: false, regionAck: false, onSourceAck() {}, onRegionAck() {}, onPreviewReady() {},
};

function parentOf(node, target, parent = null) {
  if (node === target) return parent;
  if (!node || typeof node !== 'object') return null;
  for (const child of node.props?.children?.flat(Infinity) || []) {
    const found = parentOf(child, target, node);
    if (found) return found;
  }
  return null;
}

test('teacher answers remain reachable while desktop original comparison is collapsed', () => {
  const layout = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBody.tsx', 'TemplateEditorBody', {
    '../../../lib/templateDocumentOperations': operations,
    './TemplateEditorOutline': { TemplateEditorOutline: 'TemplateEditorOutline' },
    './TemplatePaperCanvas': { TemplatePaperCanvas: 'TemplatePaperCanvas' },
    './TemplateOriginalPanel': { TemplateOriginalPanel: 'TemplateOriginalPanel' },
    './TemplateSourceReview': { TemplateSourceReview: 'TemplateSourceReview' },
  }, props);
  const tree = layout.render();
  const answers = layout.find(tree, 'TemplateSourceReview');
  const original = layout.find(tree, 'TemplateOriginalPanel');
  assert.match(parentOf(tree, original).props.className, /hidden/);
  assert.doesNotMatch(parentOf(tree, answers).props.className, /hidden/);
});

test('desktop original source panel stays self-start and scrolls within its bounded pane', async t => {
  const prior = Object.getOwnPropertyDescriptor(globalThis, 'window');
  Object.defineProperty(globalThis, 'window', { configurable: true, value: { matchMedia: () => ({ matches: true }) } });
  t.after(() => prior ? Object.defineProperty(globalThis, 'window', prior) : delete globalThis.window);
  const layout = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBody.tsx', 'TemplateEditorBody', {
    '../../../lib/templateDocumentOperations': operations,
    './TemplateEditorOutline': { TemplateEditorOutline: 'TemplateEditorOutline' },
    './TemplatePaperCanvas': { TemplatePaperCanvas: 'TemplatePaperCanvas' },
    './TemplateOriginalPanel': { TemplateOriginalPanel: 'TemplateOriginalPanel' },
    './TemplateSourceReview': { TemplateSourceReview: 'TemplateSourceReview' },
  }, { ...props, showOriginal: true, anchor: { asset_id: 'docx', page: 8 } });
  const tree = layout.render();
  const panel = layout.find(tree, 'TemplateOriginalPanel');
  const wrapper = parentOf(tree, panel);
  const scrolls = [];
  wrapper.props.ref.current = { scrollIntoView: options => scrolls.push(options) };
  assert.match(wrapper.props.className, /lg:sticky/);
  assert.match(wrapper.props.className, /self-start/);
  assert.match(wrapper.props.className, /lg:max-h-\[calc\(100dvh-5rem\)\]/);
  assert.match(wrapper.props.className, /lg:overflow-y-auto/);
  await layout.settle();
  assert.deepEqual(scrolls, []);
});

test('mobile source location automatically scrolls the newly opened original panel into view', async t => {
  const prior = Object.getOwnPropertyDescriptor(globalThis, 'window');
  Object.defineProperty(globalThis, 'window', { configurable: true, value: { matchMedia: () => ({ matches: false }) } });
  t.after(() => prior ? Object.defineProperty(globalThis, 'window', prior) : delete globalThis.window);
  const anchor = { asset_id: 'docx', page: 8 };
  const layout = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBody.tsx', 'TemplateEditorBody', {
    '../../../lib/templateDocumentOperations': operations,
    './TemplateEditorOutline': { TemplateEditorOutline: 'TemplateEditorOutline' },
    './TemplatePaperCanvas': { TemplatePaperCanvas: 'TemplatePaperCanvas' },
    './TemplateOriginalPanel': { TemplateOriginalPanel: 'TemplateOriginalPanel' },
    './TemplateSourceReview': { TemplateSourceReview: 'TemplateSourceReview' },
  }, { ...props, showOriginal: true, anchor });
  const tree = layout.render();
  const panel = layout.find(tree, 'TemplateOriginalPanel');
  const wrapper = parentOf(tree, panel);
  const scrolls = [];
  wrapper.props.ref.current = { scrollIntoView: options => scrolls.push(options) };
  await layout.settle();
  assert.equal(panel.props.anchor, anchor);
  assert.deepEqual(scrolls, [{ behavior: 'smooth', block: 'start' }]);
  assert.doesNotMatch(wrapper.props.className, /hidden/);
});

test('question attributes stay folded until the keyboard reachable question selector is pressed', () => {
  const dependencies = {
    '../../../lib/templateDocumentOperations': operations,
    '../../../lib/templateDocumentImageOperations': imageOperations,
    './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
  };
  let changedKind = null;
  const props = {
    question: { id: 'q1', number_label: '1.', kind: null, score_x100: null, blocks: [], material_ids: [], children: [], options: [] },
    index: 0, sectionId: 's1', sectionTitle: '一、选择题', document: { template_id: 't1', sections: [{ id: 's1', materials: [], questions: [] }] },
    assetUrls: {}, siblingCount: 1, onReorder() {}, onSelect() {}, onChange() {}, onPatch: (_id, patch) => { changedKind = patch.kind; }, onMove() {}, onDelete() {}, onLocate() {}, onComposition() {}, onSplit() {},
  };
  const folded = setupHarness('pages/foolproof-setup/wizard/TemplateQuestionNode.tsx', 'TemplateQuestionNode', dependencies, { ...props, selected: new Set() });
  const paper = folded.render();
  assert.equal(folded.find(paper, 'select'), null);
  assert.equal(folded.find(paper, 'button').props['aria-pressed'], false);
  const active = setupHarness('pages/foolproof-setup/wizard/TemplateQuestionNode.tsx', 'TemplateQuestionNode', dependencies, { ...props, selected: new Set(['q1']) });
  const typeSelect = active.find(active.render(), 'select');
  assert.ok(typeSelect);
  const options = typeSelect.props.children.flat(Infinity);
  assert.deepEqual(options.map(option => [option.props.value, option.props.children[0]]), [
    ['', '题型待核对'], ['single_choice', '单项选择'], ['multiple_choice', '多项选择'], ['true_false', '判断'],
    ['fill_blank', '填空'], ['solution', '解答'], ['short_answer', '简答'], ['essay', '作文'], ['material_group', '材料题组'],
  ]);
  typeSelect.props.onChange({ target: { value: 'short_answer' } });
  assert.equal(changedKind, 'short_answer');
});

test('DOCX originals with derived page URLs show page navigation and retain the original-file link', () => {
  const api = {
    templateAssetUrl: () => '/assets/source.docx', templatePageUrl: (_id, _asset, page) => `/pages/${page}`,
    resolveTemplateUrl: url => `http://localhost${url}`,
  };
  const viewer = setupHarness('pages/foolproof-setup/wizard/TemplateOriginalPanel.tsx', 'TemplateOriginalPanel', {
    '../../../lib/api': { api },
    './templateSourceCoverage': sourceCoverage,
  }, {
    templateId: 't1', record: { page_count: 2, target_region: {}, source_region: null, completeness_evidence: null },
    assetUrls: {}, assetDetails: { docx: { role: 'original', filename: 'source.docx', media_type: 'application/docx', page_urls: [
      { page: 1, url: '/derived/1', preview_asset_id: 'preview-1' }, { page: 2, url: '/derived/2', preview_asset_id: 'preview-2' },
    ] } }, anchor: { asset_id: 'docx', page: null }, regionDifference: false,
    onSourceAck() {}, onRegionAck() {}, onPreviewReady() {}, sourceAck: false, regionAck: true,
  });
  const tree = viewer.render();
  assert.ok(viewer.find(tree, 'img'));
  assert.match(JSON.stringify(tree), /原件下一页/);
  assert.equal(viewer.find(tree, 'a').props.href, 'http://localhost/assets/source.docx');
});

test('finishing a table edit does not bubble back into edit mode', () => {
  const table = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBlock.tsx', 'TemplateEditorBlock', {
    '../../../lib/api': { api: { templateAssetUrl: () => '/asset', resolveTemplateUrl: url => url } },
    '../../../lib/math': { MathRenderer: 'MathRenderer' },
  }, {
    block: { id: 'table', type: 'table', origin: 'source', rows: [['cell']], source_anchor: null }, templateId: 't1',
    onChange() {}, onSource() {}, onComposition() {},
  });
  const paper = table.render();
  const outer = table.find(paper, 'div');
  outer.props.onClick();
  const finish = table.find(table.render(), 'button');
  const event = { stopped: false, stopPropagation() { this.stopped = true; } };
  finish.props.onClick(event);
  if (!event.stopped) outer.props.onClick();
  assert.equal(table.find(table.render(), 'button'), null);
});

test('editor uses a viewport portal and a bounded scroll body without a sticky wrapping header', () => {
  const root = readFileSync(new URL('../apps/web/src/pages/foolproof-setup/wizard/TemplateDocumentEditor.tsx', import.meta.url), 'utf8');
  const body = readFileSync(new URL('../apps/web/src/pages/foolproof-setup/wizard/TemplateEditorBody.tsx', import.meta.url), 'utf8');
  const header = readFileSync(new URL('../apps/web/src/pages/foolproof-setup/wizard/TemplateEditorHeader.tsx', import.meta.url), 'utf8');
  assert.match(root, /createPortal\(/);
  assert.match(root, /fixed inset-0[^"`]*h-\[100dvh\][^"`]*overflow-hidden/);
  assert.match(root, /min-h-0 flex-1 overflow-y-auto overscroll-contain/);
  assert.match(body, /grid min-h-full/);
  assert.doesNotMatch(header, /sticky top-0/);
});

test('narrow section header gives the full-width title its own row above section actions', () => {
  const canvas = setupHarness('pages/foolproof-setup/wizard/TemplatePaperCanvas.tsx', 'TemplatePaperCanvas', {
    '../../../lib/templateDocumentOperations': operations,
    '../../../lib/templateDocumentImageOperations': imageOperations,
    './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
    './TemplateQuestionNode': { TemplateQuestionNode: 'TemplateQuestionNode' },
  }, {
    document: { template_id: 't1', document: { id: 'd1', title: '测试卷', total_score_x100: 500, blocks: [] },
      sections: [{ id: 's1', title: '二、【合成测试】大题标题', score_x100: 500, blocks: [], materials: [], questions: [] }] },
    assetUrls: {}, selected: new Set(), onSelected() {}, onChange() {}, onLocate() {}, onComposition() {},
  });
  const tree = canvas.render();
  const title = findInputByLabel(tree, '第1大题标题');
  assert.match(title.props.className, /w-full/);
  assert.match(parentOf(tree, title).props.className, /flex-col/);
});

function findInputByLabel(node, label) {
  if (!node || typeof node !== 'object') return null;
  if (node.type === 'input' && node.props['aria-label'] === label) return node;
  for (const child of node.props?.children?.flat(Infinity) || []) {
    const found = findInputByLabel(child, label);
    if (found) return found;
  }
  return null;
}
