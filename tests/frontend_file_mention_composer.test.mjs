import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
function renderComposer({ composing = false, busy = false, canMessage = true, canUpload = true, files = [], purposeReason = '', runtime, role = 'teacher', supplementaryAttachments = false } = {}) {
  let cursor = 0, calls = [], changes = [];
  const handle = { getDraft: () => ({ text: '参考 @x.pdf', refs: { referenced_file_ids: ['uploaded-id'] } }),
    isComposing: () => composing, openMenu: () => calls.push(['open']), focus() {} };
  const refs = [{ current: handle }, { current: { click() { calls.push(['picker']); } } }];
  const React = { useRef(initial) { const slot = cursor++; return refs[slot] ||= { current: initial }; } };
  const { ConversationComposer } = loadMentionModule('ConversationComposer', { react: React,
    'react-dom': { createPortal() { throw Error('Portal needs the browser flow test'); } },
    './FileMentionEditor': { FileMentionEditor: 'Editor' },
    '../../components/WorkbenchSelect': { WorkbenchSelect: 'WorkbenchSelect' },
    'lucide-react': { AtSign: 'AtSign', Paperclip: 'Paperclip', Send: 'Send', Trash2: 'Trash2', X: 'X' } });
  const state = { snapshot: { session_id: 's', exam_id: 'e', files: [], execution_runtime: runtime, capabilities: {
    can_message: canMessage, can_upload: canUpload } }, files, busy, role, uploadPurposeReason: purposeReason,
    uploadPurposeForFile: () => 'supplementary', setUploadPurpose: (...args) => calls.push(['purpose', ...args]), text: '参考 @x.pdf',
    setText: value => changes.push(value), setFiles: value => changes.push(value),
    markWebSupplement: file => calls.push(['supplement', file]),
    send: async (...args) => { calls.push(['send', ...args]); } };
  const tree = ConversationComposer({ state, supplementaryAttachments });
  return { tree, calls, changes };
}
test('composer submits only the editor draft and true IDs, while mention button itself never sends', () => {
  const { tree, calls, changes } = renderComposer();
  const mention = treeNodes(tree, 'button').find(button => button.props['aria-label'] === '引用文件');
  let prevented = false;
  mention.props.onMouseDown({ preventDefault() { prevented = true; } }); mention.props.onClick();
  assert.equal(prevented, true); assert.deepEqual(calls, [['open']]);
  treeNodes(tree, 'form')[0].props.onSubmit({ preventDefault() {} });
  assert.deepEqual(calls[1], ['send', '参考 @x.pdf', { referenced_file_ids: ['uploaded-id'] }]);
  assert.deepEqual(changes, []);
  assert.equal(treeNodes(tree, 'input')[0].props['aria-label'], '添加参考卷附件');
});

test('offline background disables send with a reason while preserving editable text and attachments', () => {
  const h = renderComposer({ runtime: { ready: false, message: '后台执行服务不可用' } });
  const submit = treeNodes(h.tree, 'button').find(b => b.props.type === 'submit');
  assert.equal(submit.props.disabled, true); assert.equal(submit.props.title, '后台执行服务不可用');
  treeNodes(h.tree, 'form')[0].props.onSubmit({ preventDefault() {} });
  assert.deepEqual(h.calls, []); assert.deepEqual(h.changes, []);
  assert.equal(treeNodes(h.tree, 'input')[0].props.disabled, false);
});
test('IME, busy and missing send permission never dispatch; upload permission is respected', () => {
  for (const configuration of [{ composing: true }, { busy: true }, { canMessage: false, canUpload: false }]) {
    const { tree, calls } = renderComposer(configuration);
    treeNodes(tree, 'form')[0].props.onSubmit({ preventDefault() {} });
    assert.deepEqual(calls, []);
    if (configuration.busy || configuration.canUpload === false) assert.equal(treeNodes(tree, 'input')[0].props.disabled, true);
  }
});

test('pending attachments expose purpose selectors, reject empty primary and respect upload permission', () => {
  const file = { name: 'scope.png', size: 1, type: 'image/png' };
  const { tree, calls } = renderComposer({ files: [file], purposeReason: '请至少选择一份参考卷' });
  const select = treeNodes(tree, 'WorkbenchSelect')[0];
  assert.equal(select.props.ariaLabel, '附件用途 scope.png');
  assert.equal(select.props.value, 'supplementary');
  select.props.onChange('template');
  assert.deepEqual(calls, [['purpose', file, 'template']]);
  assert.equal(treeNodes(tree, 'button').find(button => button.props.type === 'submit').props.disabled, true);
  const denied = renderComposer({ files: [file], canUpload: false });
  assert.equal(treeNodes(denied.tree, 'WorkbenchSelect')[0].props.disabled, true);
});

test('pasted attachments append to latest pending files without dispatch and obey upload permission', () => {
  const file = { name: '要求.docx', size: 8 }, prior = { name: '旧附件.pdf', size: 9 };
  const accepted = renderComposer();
  treeNodes(accepted.tree, 'Editor')[0].props.onFiles([file]);
  assert.deepEqual(accepted.changes[0]([prior]), [prior, file]);
  assert.deepEqual(accepted.calls, []);
  for (const config of [{ busy: true }, { canUpload: false }]) {
    const denied = renderComposer(config);
    treeNodes(denied.tree, 'Editor')[0].props.onFiles([file]);
    assert.deepEqual(denied.changes, []); assert.deepEqual(denied.calls, []);
  }
});

test('reviewer view cannot send, upload or paste attachments', () => {
  const h = renderComposer({ role: 'reviewer' });
  assert.equal(treeNodes(h.tree, 'button').find(b => b.props.type === 'submit').props.disabled, true);
  assert.equal(treeNodes(h.tree, 'input')[0].props.disabled, true);
  treeNodes(h.tree, 'form')[0].props.onSubmit({ preventDefault() {} });
  treeNodes(h.tree, 'Editor')[0].props.onFiles([{ name: 'test.pdf' }]);
  assert.deepEqual(h.calls, []); assert.deepEqual(h.changes, []);
});

test('preparation composer marks file-picker and pasted inputs as supplementary without sending', () => {
  const file = { name: '补充.pdf', size: 8 };
  for (const via of ['picker', 'paste']) {
    const h = renderComposer({ supplementaryAttachments: true });
    if (via === 'picker') {
      const input = treeNodes(h.tree, 'input')[0];
      assert.equal(input.props['aria-label'], '添加补充附件');
      input.props.onChange({ target: { files: [file], value: 'selected' } });
    } else treeNodes(h.tree, 'Editor')[0].props.onFiles([file]);
    assert.deepEqual(h.calls, [['supplement', file]]);
    assert.deepEqual(h.changes[0]([]), [file]);
  }
  const denied = renderComposer({ supplementaryAttachments: true, role: 'reviewer' });
  treeNodes(denied.tree, 'Editor')[0].props.onFiles([file]);
  assert.deepEqual(denied.calls, []);
});
