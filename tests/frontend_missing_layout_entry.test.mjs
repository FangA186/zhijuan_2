import test from 'node:test';
import assert from 'node:assert/strict';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
const { ReferenceLayoutCard } = loadMentionModule('ReferenceLayoutCard', {
  react: { useState: init => [init, () => {}] },
});
const snapshot = { structure: { template_id: 't' }, files: [{ kind: 'original', template_id: 't' }] };
test('missing layout has a current-source preparation entry without pretending it is locked', () => {
  const calls = []; const tree = ReferenceLayoutCard({ snapshot, busy: false, onPrepare: id => { calls.push(id); return Promise.resolve(); } });
  const button = treeNodes(tree, 'button')[0]; assert.equal(button.props.children, '分析参考卷版式');
  button.props.onClick(); assert.deepEqual(calls, ['t']);
  assert.doesNotMatch(JSON.stringify(tree), /锁定此版式|重新规划/);
});
test('missing layout entry does not use a foreign or superseded reference', () => {
  assert.equal(ReferenceLayoutCard({ snapshot: { ...snapshot, files: [{ kind: 'original', template_id: 'old' }] } }), null);
  assert.equal(ReferenceLayoutCard({ snapshot: { ...snapshot, native_layout: {} } }), null);
});
test('candidate preview uses the session-bound preview endpoint, not original-asset downloads', () => {
  const tree = ReferenceLayoutCard({ snapshot: { session_id: 's', reference_layout: {
    template_id: 't', status: 'REVIEW_REQUIRED', preview_asset_id: 'preview' } }, busy: false });
  const link = treeNodes(tree, 'a')[0];
  assert.equal(link.props.href, '/v1/workbench/sessions/s/reference-layout/preview/preview');
  assert.equal(treeNodes(tree, 'button').length, 0);
});
