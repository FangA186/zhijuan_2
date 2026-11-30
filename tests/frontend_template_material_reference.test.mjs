import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness } from './frontend_setup_harness.mjs';
import * as operations from '../apps/web/src/lib/templateDocumentOperations.ts';
import * as imageOperations from '../apps/web/src/lib/templateDocumentImageOperations.ts';

const longMaterial = 'MATERIAL_BODY_SENTINEL '.repeat(40);
const block = (id, text) => ({ id, type: 'text', origin: 'source', text, source_ids: [`source-${id}`], source_anchor: null });
const makeDocument = () => ({ template_id: 't1', document: { id: 'doc', title: '测试卷', total_score_x100: 100, blocks: [] },
  sections: [{ id: 's1', title: '一、阅读', score_x100: 100, blocks: [],
    materials: [{ id: 'm1', blocks: [block('m1-block', longMaterial)] }, { id: 'm2', blocks: [block('m2-block', '第二材料全文')] }],
    questions: [{ id: 'q1', number_label: '1.', kind: 'short_answer', score_x100: 100, blocks: [], options: [],
      material_ids: ['m1', 'm2'], children: [] }] }], unresolved: [], source_handling: [] });

function collect(node, type, result = []) {
  if (Array.isArray(node)) node.forEach(child => collect(child, type, result));
  else if (node && typeof node === 'object') {
    if (node.type === type) result.push(node);
    collect(node.props?.children, type, result);
  }
  return result;
}

test('questions show short material references instead of repeated full source text', () => {
  const document = makeDocument(); const located = [];
  const node = setupHarness('pages/foolproof-setup/wizard/TemplateQuestionNode.tsx', 'TemplateQuestionNode', {
    '../../../lib/templateDocumentOperations': operations,
    '../../../lib/templateDocumentImageOperations': imageOperations,
    './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
  }, { question: document.sections[0].questions[0], index: 0, siblingCount: 1, sectionId: 's1', sectionTitle: '一、阅读',
    document, selected: new Set(), assetUrls: {}, onReorder() {}, onSelect() {}, onChange() {}, onPatch() {}, onMove() {},
    onDelete() {}, onLocate() {}, onComposition() {}, onSplit() {}, onLocateMaterial(id) { located.push(id); } });
  const tree = node.render();
  const refs = collect(tree, 'button').filter(button => String(button.props.children).startsWith('材料'));
  assert.deepEqual(refs.map(button => button.props.children.flat(Infinity).join('')), ['材料1', '材料2']);
  refs[0].props.onClick();
  assert.deepEqual(located, ['m1']);
  const rendered = JSON.stringify(tree);
  assert.equal(rendered.includes(longMaterial), false);
  assert.equal(rendered.includes('第二材料全文'), false);
});

test('paper canvas renders material body once and navigation scrolls its stable container into view', t => {
  const priorDocument = Object.getOwnPropertyDescriptor(globalThis, 'document');
  let scrolled = '';
  Object.defineProperty(globalThis, 'document', { configurable: true, value: {
    getElementById(id) { return { scrollIntoView() { scrolled = id; } }; },
  } });
  t.after(() => priorDocument ? Object.defineProperty(globalThis, 'document', priorDocument) : delete globalThis.document);
  const canvas = setupHarness('pages/foolproof-setup/wizard/TemplatePaperCanvas.tsx', 'TemplatePaperCanvas', {
    '../../../lib/templateDocumentOperations': operations,
    '../../../lib/templateDocumentImageOperations': imageOperations,
    './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
    './TemplateQuestionNode': { TemplateQuestionNode: 'TemplateQuestionNode' },
  }, { document: makeDocument(), assetUrls: {}, selected: new Set(), onSelected() {}, onChange() {}, onLocate() {}, onComposition() {} });
  const tree = canvas.render();
  const questionNode = collect(tree, 'TemplateQuestionNode')[0];
  questionNode.props.onLocateMaterial('m1');
  assert.equal(scrolled, 'template-material-m1');
  const materialBlocks = collect(tree, 'TemplateEditorBlock').filter(item => item.props.block.id === 'm1-block');
  assert.equal(materialBlocks.length, 1);
});
