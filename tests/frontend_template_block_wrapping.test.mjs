import test from 'node:test';
import assert from 'node:assert/strict';
import { setupHarness } from './frontend_setup_harness.mjs';

function byClass(node, token) {
  if (!node || typeof node !== 'object') return null;
  if (typeof node.props?.className === 'string' && node.props.className.includes(token)) return node;
  for (const child of node.props?.children?.flat(Infinity) || []) {
    const found = byClass(child, token); if (found) return found;
  }
  return null;
}

test('long answer lines wrap inside the paper width without removing source characters', () => {
  const text = `列式与计算：${'_'.repeat(64)}`;
  const block = { id: 'answer-line', type: 'text', origin: 'source', text, source_ids: ['s-answer'],
    source_anchor: { asset_id: 'original', page: 1 } };
  const harness = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBlock.tsx', 'TemplateEditorBlock', {
    '../../../lib/api': { api: { templateAssetUrl: () => '/asset', resolveTemplateUrl: url => url } },
    '../../../lib/math': { MathRenderer: 'MathRenderer' },
  }, { block, templateId: 't1', onChange() {}, onSource() {}, onComposition() {} });
  const tree = harness.render();
  const wrapper = byClass(tree, 'hover:bg-indigo-50/50');
  const button = harness.find(tree, 'button');
  assert.match(wrapper.props.className, /min-w-0/);
  assert.match(button.props.className, /overflow-wrap:anywhere/);
  assert.ok(JSON.stringify(tree).includes(text), 'original underscore line remains editable content');
});

test('text wrapping does not change table horizontal scrolling or math layout', () => {
  const dependencies = {
    '../../../lib/api': { api: { templateAssetUrl: () => '/asset', resolveTemplateUrl: url => url } },
    '../../../lib/math': { MathRenderer: 'MathRenderer' },
  };
  const props = { templateId: 't1', onChange() {}, onSource() {}, onComposition() {} };
  const table = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBlock.tsx', 'TemplateEditorBlock', dependencies,
    { ...props, block: { id: 'table', type: 'table', origin: 'source', rows: [['cell']], source_anchor: null } });
  assert.match(table.find(table.render(), 'div').props.className, /overflow-x-auto/);
  const math = setupHarness('pages/foolproof-setup/wizard/TemplateEditorBlock.tsx', 'TemplateEditorBlock', dependencies,
    { ...props, block: { id: 'math', type: 'math', origin: 'source', text: 'x^2', source_anchor: null } });
  const tree = math.render();
  assert.doesNotMatch(byClass(tree, 'hover:bg-indigo-50/50').props.className, /overflow-wrap/);
  assert.doesNotMatch(math.find(tree, 'button').props.className, /overflow-wrap/);
});
