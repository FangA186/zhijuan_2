import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness } from './frontend_setup_harness.mjs';
import { movePublicImageToQuestion, movePublicImageWithinQuestion, questionImageTargets } from '../apps/web/src/lib/templateDocumentImageOperations.ts';
import * as operations from '../apps/web/src/lib/templateDocumentOperations.ts';

const sourceId = 'f1-8168a43208-xml-p89-i1';
const imageBlock = () => ({ id: 'image-p89-i1', type: 'image', origin: 'source', text: '', asset_id: 'asset-p89-i1',
  source_ids: [sourceId], source_anchor: { asset_id: 'original-docx', page: 5, paragraph_id: 'xml-p89', bbox: null } });
const question = (id, number, blocks = [], children = []) => ({ id, number_label: number, kind: children.length ? 'material_group' : 'short_answer',
  score_x100: null, blocks, options: [], material_ids: [], children });
const document = () => ({ schema_version: 2, template_id: 't-main', source_kind: 'upload',
  document: { id: 'doc', title: '主卷合成测试', duration_minutes: null, total_score_x100: null, blocks: [], source_ids: [] },
  sections: [{ id: 'sec4', title: '四、阅读与表达', score_x100: null, blocks: [], materials: [], questions: [
    question('q10', '10.', [], [question('q10_3', '(3)', [imageBlock()])]), question('q11', '11.'),
  ] }], assets: [{ id: 'asset-p89-i1', filename: 'p89.png', media_type: 'image/png' }], unresolved: [],
  source_handling: [{ source_id: sourceId, disposition: 'document', node_id: 'q10_3', reason: null, teacher_acknowledged: false }] });

test('public image moves between nested and top-level questions without changing pixels or provenance', () => {
  const before = document();
  const originalBlock = before.sections[0].questions[0].children[0].blocks[0];
  const targets = questionImageTargets(before);
  assert.deepEqual(targets.map(item => item.id), ['q10', 'q10_3', 'q11']);
  assert.match(targets[2].label, /四、阅读与表达.*11/);
  const moved = movePublicImageToQuestion(before, originalBlock.id, 'q11');
  const child = moved.sections[0].questions[0].children[0];
  const target = moved.sections[0].questions[1];
  assert.deepEqual(child.blocks, []);
  assert.deepEqual(target.blocks, [originalBlock]);
  assert.deepEqual(target.blocks[0], originalBlock);
  assert.equal(target.blocks[0].id, 'image-p89-i1');
  assert.equal(target.blocks[0].asset_id, 'asset-p89-i1');
  assert.deepEqual(target.blocks[0].source_anchor, { asset_id: 'original-docx', page: 5, paragraph_id: 'xml-p89', bbox: null });
  assert.deepEqual(target.blocks[0].source_ids, [sourceId]);
  assert.equal(moved.source_handling[0].node_id, 'q11');
  assert.equal(before.sections[0].questions[0].children[0].blocks[0], originalBlock);
  assert.deepEqual(movePublicImageToQuestion(before, originalBlock.id, 'missing'), before);
});

test('same-question image up/down changes only the owner block order and keeps source ledger fixed', () => {
  const before = document();
  const child = before.sections[0].questions[0].children[0];
  child.blocks = [
    { id: 'caption-before', type: 'text', origin: 'teacher', text: '图示说明', source_ids: [], source_anchor: null },
    imageBlock(),
    { id: 'answer-box-1', type: 'text', origin: 'teacher', text: '________', source_ids: [], source_anchor: null },
    { id: 'answer-box-2', type: 'text', origin: 'teacher', text: '________', source_ids: [], source_anchor: null },
  ];
  const movedUp = movePublicImageWithinQuestion(before, 'image-p89-i1', -1);
  assert.deepEqual(movedUp.sections[0].questions[0].children[0].blocks.map(item => item.id),
    ['image-p89-i1', 'caption-before', 'answer-box-1', 'answer-box-2']);
  const movedDown = movePublicImageWithinQuestion(movedUp, 'image-p89-i1', 1);
  assert.deepEqual(movedDown.sections[0].questions[0].children[0].blocks.map(item => item.id),
    ['caption-before', 'image-p89-i1', 'answer-box-1', 'answer-box-2']);
  assert.deepEqual(movedDown.sections[0].questions[0].children[0].blocks[1], imageBlock());
  assert.deepEqual(movedDown.source_handling, before.source_handling);
  assert.deepEqual(movePublicImageWithinQuestion(before, 'image-p89-i1', -1).source_handling, before.source_handling);
});

test('public image context action opens nested question targets and keeps a separate source link', () => {
  const picked = []; const reordered = [];
  const targets = [{ id: 'q10_3', label: '四、阅读与表达 · 10. (3)' }, { id: 'q11', label: '四、阅读与表达 · 11.' }];
  const image = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBlock.tsx', 'TemplateEditorBlock', {
    '../../../lib/api': { api: { templateAssetUrl: () => '/asset', resolveTemplateUrl: url => url } },
    '../../../lib/math': { MathRenderer: 'MathRenderer' },
  }, { block: imageBlock(), templateId: 't-main', assetUrls: { 'asset-p89-i1': '/asset/p89' },
    currentQuestionId: 'q10_3', questionTargets: targets, onMoveImage: id => picked.push(id),
    canMoveImageUp: true, canMoveImageDown: false, onReorderImage: offset => reordered.push(offset), onChange() {},
    onSource() {}, onComposition() {} });
  const paper = image.render();
  const open = findButton(paper, '移动到题目');
  assert.ok(open, 'public question image has a keyboard-accessible move action');
  findButton(paper, '图片上移').props.onClick();
  assert.deepEqual(reordered, [-1]);
  assert.equal(findButton(paper, '图片下移').props.disabled, true);
  open.props.onClick();
  const select = findByLabel(image.render(), '移动图片到题目');
  assert.ok(select);
  assert.deepEqual(select.props.children.flat(Infinity).map(option => option.props.value), ['', 'q11']);
  select.props.onChange({ target: { value: 'q11' } });
  assert.deepEqual(picked, ['q11']);
  assert.ok(findButton(image.render(), '定位原件'));
});

test('same-owner image reorder remains available when there is no other question target', () => {
  const image = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBlock.tsx', 'TemplateEditorBlock', {
    '../../../lib/api': { api: { templateAssetUrl: () => '/asset', resolveTemplateUrl: url => url } },
    '../../../lib/math': { MathRenderer: 'MathRenderer' },
  }, { block: imageBlock(), templateId: 't-main', currentQuestionId: 'q10_3',
    questionTargets: [{ id: 'q10_3', label: '四、阅读与表达 · 10. (3)' }],
    canMoveImageUp: true, canMoveImageDown: false, onReorderImage() {}, onMoveImage() {},
    onChange() {}, onSource() {}, onComposition() {} });
  const tree = image.render();
  assert.ok(findButton(tree, '图片上移'));
  assert.equal(findButton(tree, '图片下移').props.disabled, true);
  assert.equal(findButton(tree, '移动到题目'), null);
});

test('question-canvas image action applies the move operation to the selected target', () => {
  const before = document(); let changed = null;
  const current = before.sections[0].questions[0].children[0];
  current.blocks.unshift({ id: 'caption-before', type: 'text', origin: 'teacher', text: '说明', source_ids: [], source_anchor: null });
  const questionNode = setupHarness('pages/foolproof-setup/wizard/TemplateQuestionNode.tsx', 'TemplateQuestionNode', {
    '../../../lib/templateDocumentOperations': operations,
    '../../../lib/templateDocumentImageOperations': { movePublicImageToQuestion },
    './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
  }, { question: current, index: 2, siblingCount: 3, sectionId: 'sec4', sectionTitle: '四、阅读与表达',
    document: before, selected: new Set(), questionTargets: questionImageTargets(before), assetUrls: {},
    onReorder() {}, onSelect() {}, onChange(value) { changed = value; }, onPatch() {}, onMove() {}, onDelete() {},
    onLocate() {}, onComposition() {}, onSplit() {} });
  const image = findBlock(questionNode.render(), 'image-p89-i1');
  assert.ok(image);
  image.props.onMoveImage('q11');
  assert.deepEqual(changed.sections[0].questions[0].children[0].blocks.map(item => item.id), ['caption-before']);
  assert.equal(changed.sections[0].questions[1].blocks[0].id, 'image-p89-i1');
  assert.equal(changed.source_handling[0].node_id, 'q11');
});

test('question-canvas same-question image order buttons call the snapshot operation', () => {
  const before = document(); let changed = null;
  const current = before.sections[0].questions[0].children[0];
  current.blocks.unshift({ id: 'caption-before', type: 'text', origin: 'teacher', text: '说明', source_ids: [], source_anchor: null });
  current.blocks.push({ id: 'empty-box', type: 'text', origin: 'teacher', text: '________', source_ids: [], source_anchor: null });
  const questionNode = setupHarness('pages/foolproof-setup/wizard/TemplateQuestionNode.tsx', 'TemplateQuestionNode', {
    '../../../lib/templateDocumentOperations': operations,
    '../../../lib/templateDocumentImageOperations': { movePublicImageToQuestion, movePublicImageWithinQuestion },
    './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
  }, { question: current, index: 2, siblingCount: 3, sectionId: 'sec4', sectionTitle: '四、阅读与表达',
    document: before, selected: new Set(), questionTargets: questionImageTargets(before), assetUrls: {},
    onReorder() {}, onSelect() {}, onChange(value) { changed = value; }, onPatch() {}, onMove() {}, onDelete() {},
    onLocate() {}, onComposition() {}, onSplit() {} });
  const image = findBlock(questionNode.render(), 'image-p89-i1');
  assert.equal(image.props.canMoveImageUp, true);
  assert.equal(image.props.canMoveImageDown, true);
  image.props.onReorderImage(-1);
  assert.deepEqual(changed.sections[0].questions[0].children[0].blocks.map(item => item.id),
    ['image-p89-i1', 'caption-before', 'empty-box']);
  assert.deepEqual(changed.source_handling, before.source_handling);
});

test('unclassified/private image sources do not expose public image ownership controls', () => {
  for (const disposition of ['answer', 'unclassified', 'excluded']) {
    const before = document();
    before.source_handling[0].disposition = disposition;
    const current = before.sections[0].questions[0].children[0];
    const questionNode = setupHarness('pages/foolproof-setup/wizard/TemplateQuestionNode.tsx', 'TemplateQuestionNode', {
      '../../../lib/templateDocumentOperations': operations,
      '../../../lib/templateDocumentImageOperations': { movePublicImageToQuestion },
      './TemplateEditorBlock': { TemplateEditorBlock: 'TemplateEditorBlock' },
    }, { question: current, index: 2, siblingCount: 3, sectionId: 'sec4', sectionTitle: '四、阅读与表达',
      document: before, selected: new Set(), questionTargets: questionImageTargets(before), assetUrls: {},
      onReorder() {}, onSelect() {}, onChange() {}, onPatch() {}, onMove() {}, onDelete() {}, onLocate() {},
      onComposition() {}, onSplit() {} });
    const image = questionNode.find(questionNode.render(), 'TemplateEditorBlock');
    assert.equal(image.props.onMoveImage, undefined, `${disposition} image is not a public document image`);
  }
});

function findButton(node, label) {
  if (!node || typeof node !== 'object') return null;
  if (node.type === 'button' && JSON.stringify(node.props.children).includes(label)) return node;
  for (const child of node.props?.children?.flat(Infinity) || []) {
    const found = findButton(child, label); if (found) return found;
  }
  return null;
}

function findBlock(node, id) {
  if (!node || typeof node !== 'object') return null;
  if (node.type === 'TemplateEditorBlock' && node.props.block.id === id) return node;
  for (const child of node.props?.children?.flat(Infinity) || []) {
    const found = findBlock(child, id); if (found) return found;
  }
  return null;
}

function findByLabel(node, label) {
  if (!node || typeof node !== 'object') return null;
  if (node.type === 'select' && node.props['aria-label'] === label) return node;
  for (const child of node.props?.children?.flat(Infinity) || []) {
    const found = findByLabel(child, label); if (found) return found;
  }
  return null;
}
