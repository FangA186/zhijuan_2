import test from 'node:test';
import assert from 'node:assert/strict';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

test('offline queue has no spinner or timer, while healthy waiting remains observable', () => {
  for (const ready of [false, true]) {
    let timerCalls = 0;
    const previous = globalThis.window;
    globalThis.window = { setInterval() { timerCalls++; }, clearInterval() {} };
    try {
      const { ConversationAnalysisProgress } = loadMentionModule('ConversationAnalysisProgress', { react: {
        useState: value => [typeof value === 'function' ? value() : value, () => {}], useEffect: effect => effect(),
      } });
      const snapshot = { messages: [{ id: 'm', role: 'user', execution: { status: 'PENDING' } }],
        execution_runtime: { ready }, task: { id: 'job', kind: 'template_parse', message_id: 'm', status: 'QUEUED', stage: 'queued' } };
      const tree = ConversationAnalysisProgress({ snapshot });
      const spinning = treeNodes(tree, 'span').filter(n => n.props.className?.includes('animate-spin'));
      assert.equal(spinning.length, ready ? 1 : 0); assert.equal(timerCalls, ready ? 1 : 0);
    } finally { globalThis.window = previous; }
  }
});
