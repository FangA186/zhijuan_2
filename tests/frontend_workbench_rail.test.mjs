import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

const stubs = {
  'lucide-react': new Proxy({}, { get: () => () => null }),
  './WorkbenchRailStatus': { WorkbenchRailStatus: 'WorkbenchRailStatus' },
  './WorkbenchRailFiles': { WorkbenchRailFiles: 'WorkbenchRailFiles' },
  './WorkbenchRailActions': { WorkbenchRailActions: 'WorkbenchRailActions' },
  './WorkbenchRailDebug': { WorkbenchRailDebug: 'WorkbenchRailDebug' },
  './ConversationGuidanceCard': { ConversationGuidanceCard: 'ConversationGuidanceCard' },
};
const load = () => loadMentionModule('WorkbenchRail', stubs);
const layout = { prepare: async () => {}, render: async () => {}, adaptOverflow: async () => {} };
const snapshot = { session_id: 's', guidance: { stage: 'ready_for_input' }, files: [], task: null };

test('the rail exposes five panels and renders no stray punctuation', () => {
  const { WorkbenchRail } = load();
  const tree = WorkbenchRail({ snapshot, state: { role: 'teacher' }, panel: null, onPanel() {}, layout });
  assert.equal(treeNodes(tree, 'button').length, 3);
  assert.equal(treeNodes(tree, 'button').map(button => button.props['aria-label']).join(','),
    '任务状态,出卷要求,文件与版式');
  const withActions = WorkbenchRail({ snapshot: { ...snapshot, controls: { can_interrupt: true } },
    state: { role: 'teacher' }, panel: null, onPanel() {}, layout });
  assert.equal(treeNodes(withActions, 'button').length, 4);
  const withDebug = WorkbenchRail({ snapshot: { ...snapshot, debug_events: [{ event: 'x' }] },
    state: { role: 'teacher' }, panel: null, onPanel() {}, layout });
  assert.equal(treeNodes(withDebug, 'button').length, 4);
  assert.equal(treeNodes(tree, 'section').length, 0);
  assert.doesNotMatch(JSON.stringify(tree), /\);<\/aside>/);
});

test('only the selected panel mounts, and requirements reuse the guidance card', () => {
  const { WorkbenchRail } = load();
  for (const panel of ['status', 'files', 'actions', 'debug']) {
    const tree = WorkbenchRail({ snapshot, state: { role: 'teacher' }, panel, onPanel() {}, layout });
    assert.equal(treeNodes(tree, 'section').length + treeNodes(tree, 'WorkbenchRailStatus').length
      + treeNodes(tree, 'WorkbenchRailFiles').length + treeNodes(tree, 'WorkbenchRailActions').length
      + treeNodes(tree, 'WorkbenchRailDebug').length, 1);
  }
  const requirements = WorkbenchRail({ snapshot, state: { role: 'teacher' }, panel: 'requirements', onPanel() {}, layout });
  assert.equal(treeNodes(requirements, 'ConversationGuidanceCard').length, 1);
  const empty = WorkbenchRail({ snapshot: { ...snapshot, guidance: null }, panel: 'requirements', onPanel() {}, layout });
  assert.equal(treeNodes(empty, 'ConversationGuidanceCard').length, 0);
});

test('clicking a rail icon toggles that panel through the page-owned state', () => {
  const { WorkbenchRail } = load();
  const seen = [];
  const tree = WorkbenchRail({ snapshot, state: { role: 'teacher' }, panel: 'files', onPanel: value => seen.push(value), layout });
  const buttons = treeNodes(tree, 'button');
  buttons[2].props.onClick();
  buttons[1].props.onClick();
  assert.deepEqual(seen, [null, 'requirements']);
});
