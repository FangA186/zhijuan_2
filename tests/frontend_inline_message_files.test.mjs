import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
const { messageInlineFiles: parse, registeredInlineFile: registered } = loadMentionModule('messageInlineFiles');
const file = { asset_id: 'a', name: 'sanitized.pdf', mention_name: '原 始.pdf', media_type: 'application/pdf' };
const snapshot = { session_id: 's', exam_id: 'e', files: [
  { id: 'a', kind: 'original', status: 'READY', name: 'stored.pdf', download_url: '/trusted', session_id: 's', exam_id: 'e' },
  { id: 'foreign', kind: 'original', status: 'READY', session_id: 'other', download_url: '/foreign' },
  { id: 'generated', kind: 'generated', status: 'READY', download_url: '/generated' },
] };
test('exact original mention names stay in sentence, repeat and longest names match first', () => {
  const other = { ...file, asset_id: 'b', mention_name: '原 始.pdf.more' };
  const text = '参考 @原 始.pdf.more，与@原 始.pdf，再@原 始.pdf。';
  const result = parse({ text, file_references: [file, other], attachments: [{ asset_id: 'a', name: 'stored.pdf' }] });
  assert.equal(result.parts.map(part => part.text).join(''), text);
  assert.deepEqual(result.parts.filter(part => part.file).map(part => part.file.asset_id), ['b', 'a', 'a']);
  assert.deepEqual(result.trailing, []);
});
test('literal mentions never bind without refs; ambiguous filenames and nonmention uploads remain explicit trailing files', () => {
  assert.deepEqual(parse({ text: '@原 始.pdf' }).parts, [{ text: '@原 始.pdf' }]);
  const result = parse({ text: '@原 始.pdf', file_references: [file, { ...file, asset_id: 'b' }],
    attachments: [{ asset_id: 'extra', name: '<unsafe>.png' }] });
  assert.ok(result.parts.every(part => !part.file));
  assert.deepEqual(result.trailing.map(item => item.asset_id), ['a', 'b', 'extra']);
});
test('only current READY original identity supplies preview metadata', () => {
  assert.equal(registered(file, snapshot).download_url, '/trusted');
  for (const asset_id of ['foreign', 'generated', 'missing']) assert.equal(registered({ ...file, asset_id }, snapshot), undefined);
});
test('chip opens existing preview modal with trusted URLs; missing file is visibly unavailable', () => {
  let selected = null;
  const { MessageFileReferences } = loadMentionModule('MessageFileReferences', {
    react: { useState: () => [selected, value => { selected = value; }] },
    './FileTypeIcon': { FileTypeIcon: 'Icon' }, './FilePreviewModal': { FilePreviewModal: 'Modal' },
  });
  const message = { text: '@原 始.pdf <script>safe text</script>', file_references: [file, { ...file, asset_id: 'foreign', mention_name: 'other.pdf' }] };
  let tree = MessageFileReferences({ message, snapshot });
  const chips = treeNodes(tree, 'button');
  assert.equal(chips[0].props.disabled, false); chips[0].props.onClick();
  assert.equal(selected.name, '原 始.pdf'); assert.equal(selected.download_url, '/trusted');
  assert.equal(chips[1].props.disabled, true); assert.match(chips[1].props['aria-label'], /不可预览/);
  tree = MessageFileReferences({ message, snapshot });
  assert.equal(treeNodes(tree, 'Modal')[0].props.file.id, 'a');
  assert.equal(treeNodes(tree, 'script').length, 0);
});
