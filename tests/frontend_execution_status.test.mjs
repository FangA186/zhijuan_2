import test from 'node:test';
import assert from 'node:assert/strict';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const { executionWorking } = loadMentionModule('executionProgressState');

test('failed/cancelled/reconciling jobs cannot keep header spinning from stale guidance', () => {
  for (const status of ['FAILED', 'CANCELLED', 'RECONCILING', 'PAUSED', 'PARTIAL_FAILED', 'COMPLETED']) {
    assert.equal(executionWorking({ task: { status }, guidance: { stage: 'parsing' } }, false), false);
  }
});
test('healthy queue and actual file rendering remain active; background loss suppresses both', () => {
  assert.equal(executionWorking({ task: { status: 'QUEUED' } }, false), true);
  const render = { task: { status: 'COMPLETED' }, workflow: { stage: 'rendering' } };
  assert.equal(executionWorking(render, false), true);
  assert.equal(executionWorking({ ...render, execution_runtime: { ready: false } }, false), false);
});
