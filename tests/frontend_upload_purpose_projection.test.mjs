import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
const selection = loadMentionModule('conversationFileSelection');
const scope = { id: 'scope', name: 'scope.png', kind: 'original', media_type: 'image/png', source_purpose: 'supplementary', status: 'READY' };
const main = { id: 'main', name: 'main.docx', kind: 'original', media_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', source_purpose: 'template', template_id: 't', status: 'READY' };
test('automatic preview chooses main even after supplementary PDF/image; manual source remains available', () => {
  const aux = { ...scope, id: 'aux', media_type: 'application/pdf' };
  assert.equal(selection.preferredFile([main, aux, scope], null), main);
  assert.equal(selection.preferredFile([scope, main], { template_id: 't' }), main);
  assert.equal(selection.previewSource({ ...scope, download_url: '/scope' }), '/scope');
  assert.match(selection.fileLabel(scope, { template_id: 't' }), /补充资料/);
  assert.equal(selection.matchesStructure({ ...scope, template_id: 't' }, { template_id: 't' }), false);
  const oldPdf = { ...aux, source_purpose: undefined };
  assert.equal(selection.preferredFile([main, oldPdf], null), oldPdf); // Legacy preference retained.
});
test('gallery preserves original image accessible name and exposes purpose badge', () => {
  const { ConversationImageGallery } = loadMentionModule('ConversationImageGallery', {
    react: { useState: initial => [initial, () => {}] }, '../../lib/api': { api: { resolveTemplateUrl: value => value } },
    './FilePreviewModal': { FilePreviewModal: 'Modal' }, 'lucide-react': { ImageIcon: 'Image', ZoomIn: 'Zoom' },
  });
  const tree = ConversationImageGallery({ images: [scope], snapshot: { session_id: 's' } });
  assert.equal(treeNodes(tree, 'button')[0].props['aria-label'], '查看图片 scope.png');
  assert.ok(treeNodes(tree, 'span').some(node => node.props.children === '补充资料'));
});
