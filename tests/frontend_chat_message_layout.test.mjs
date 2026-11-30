import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
const stubs = Object.fromEntries(['WorkbenchStatusCard', 'MessageFileReferences', 'MessageExecution',
  'ConversationAgentSteps'].map(name => ['./' + name, { [name]: name }]));
const load = () => loadMentionModule('ConversationMessages', { ...stubs,
  react: { Fragment: 'Fragment', useEffect() {}, useRef: () => ({ current: null }) },
  './messageSteps': { buildMessageSteps: () => [] },
});

test('pending user-only state keeps the right bubble and mounts the single status card', () => {
  const { ConversationMessages } = load();
  const snapshot = { session_id: 's', messages: [{ id: 'm', role: 'user', text: '参考 @x.pdf',
    execution: { status: 'PENDING' }, attachments: [{ asset_id: 'a', name: 'x.pdf' }] }], files: [] };
  const tree = ConversationMessages({ snapshot, state: {}, onOpenPanel() {} });
  const article = treeNodes(tree, 'article')[0];
  assert.equal(article.props['aria-label'], '用户消息');
  assert.match(article.props.className, /justify-end/);
  assert.equal(treeNodes(tree, 'WorkbenchStatusCard').length, 1);
  assert.equal(treeNodes(tree, 'MessageExecution').length, 0);
  assert.equal(treeNodes(tree, 'MessageFileReferences').length, 1);
  assert.equal(treeNodes(tree, 'ConversationFileCapsule').length, 0);
  assert.doesNotMatch(JSON.stringify(tree), /知卷引擎|知卷助手|>你</);
});

test('secondary business cards leave the main column and are not duplicated per message', () => {
  const { ConversationMessages } = load();
  const execution = { status: 'APPLIED', version: 1, summary: 'done', export_type: 'student_pdf', open_session_id: 'old' };
  const snapshot = { session_id: 's', guidance: { stage: 'ready_for_input' }, native_layout: {},
    files: [{ kind: 'generated', id: 'g' }],
    messages: [{ id: 'u', role: 'user', text: 'export', execution }, { id: 'a', role: 'assistant', text: 'done' },
      { id: 'b', role: 'assistant', text: 'done again' }] };
  const tree = ConversationMessages({ snapshot, state: {}, onOpenPanel() {} });
  assert.equal(treeNodes(tree, 'ConversationGuidanceCard').length, 0);
  assert.equal(treeNodes(tree, 'NativeLayoutStatus').length, 0);
  assert.equal(treeNodes(tree, 'ConversationFileCapsule').length, 0);
  assert.equal(treeNodes(tree, 'WorkbenchStatusCard').length, 1);
  const user = treeNodes(tree, 'article')[0];
  assert.equal(treeNodes(user, 'MessageExecution').length, 0);
  assert.equal(treeNodes(tree, 'MessageExecution').filter(node => node.props.execution === execution).length, 1);
});

test('the status card receives the panel opener so the rail owns requirements and files', () => {
  const { ConversationMessages } = load();
  const opened = [];
  const snapshot = { session_id: 's', messages: [], files: [], guidance: { stage: 'ready_for_input' } };
  const tree = ConversationMessages({ snapshot, state: {}, onOpenPanel: panel => opened.push(panel) });
  const card = treeNodes(tree, 'WorkbenchStatusCard')[0];
  assert.equal(typeof card.props.onOpenPanel, 'function');
  card.props.onOpenPanel('requirements');
  assert.deepEqual(opened, ['requirements']);
});

test('execution actions retain export and history callbacks', () => {
  const { MessageExecution } = loadMentionModule('MessageExecution'); const called = [];
  const tree = MessageExecution({ execution: { status: 'APPLIED', version: 1, summary: 'done',
    export_type: 'student_pdf', open_session_id: 'old' }, onExport: type => called.push(type), onOpenSession: id => called.push(id) });
  for (const button of treeNodes(tree, 'button')) button.props.onClick();
  assert.deepEqual(called, ['student_pdf', 'old']);
});
