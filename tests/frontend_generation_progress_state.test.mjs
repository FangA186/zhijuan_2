import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
const { ConversationGenerationProgress: render } = loadMentionModule('ConversationGenerationProgress', {
  'lucide-react': { FileCheck: 'FileCheck', RefreshCw: 'Refresh', Sparkles: 'Sparkles', XCircle: 'Failed' },
});
const planningDone = { id: 'cc9353de', stage: 'planning', status: 'COMPLETED' };
const blocked = { stage: 'blocked', generation_mode: 'student_only',
  summary: '版式、原件、绑定或模板结构尚未锁定到当前版本', render_fit_report: { status: 'LAYOUT_UNAVAILABLE' } };
test('actual blocked planning-completed shape displays reason without spinner, progress or paid retry', () => {
  const tree = render({ workflow: blocked, task: planningDone, onRetry: assert.fail });
  const raw = JSON.stringify(tree);
  assert.match(raw, /蓝图规划已完成/); assert.match(raw, /试卷尚未生成/);
  assert.match(raw, /版式、原件、绑定或模板结构尚未锁定到当前版本/);
  assert.doesNotMatch(raw, /animate-spin|anim-breath|anim-scan|处理中|正在设计|15%/);
  assert.equal(treeNodes(tree, 'button').length, 0);
  assert.equal(treeNodes(tree, 'div').some(node => node.props.style?.width), false);
});
test('terminal planning, partial failure, pause and cancellation never claim active generation', () => {
  for (const status of ['COMPLETED', 'PARTIAL_FAILED', 'PAUSED', 'CANCELLED']) {
    const tree = render({ workflow: { stage: 'planning', summary: 'trusted reason' }, task: { ...planningDone, status }, onRetry: assert.fail });
    assert.doesNotMatch(JSON.stringify(tree), /animate-spin|anim-breath|anim-scan|正在设计|学生试卷草稿已生成/);
    assert.equal(treeNodes(tree, 'button').length, 0);
  }
});
test('real active generation and completion remain visible; failure action retained and reconciliation has no resend', () => {
  const active = render({ workflow: { stage: 'generating' }, task: { stage: 'generation', status: 'RUNNING', completed_questions: 3, total_questions: 12 } });
  assert.match(JSON.stringify(active), /3\/12/); assert.match(JSON.stringify(active), /25%/);
  const done = render({ workflow: { stage: 'completed' }, task: { stage: 'generation', status: 'COMPLETED' } });
  assert.match(JSON.stringify(done), /学生试卷草稿已生成/); assert.match(JSON.stringify(done), /100%/);
  let retried = false;
  const failure = render({ workflow: { stage: 'failed' }, onRetry: () => { retried = true; } });
  treeNodes(failure, 'button')[0].props.onClick(); assert.equal(retried, true);
  const pending = render({ workflow: { stage: 'reconciling' }, onRetry: assert.fail });
  assert.equal(treeNodes(pending, 'button').length, 0);
  assert.doesNotMatch(JSON.stringify(pending), /animate-spin|anim-scan|anim-breath/);
});

test('completed question generation is not a completed paper while workflow awaits rendering', () => {
  const task = { stage: 'generation', status: 'COMPLETED', completed_questions: 12, total_questions: 12 };
  const tree = render({ workflow: { stage: 'rendering' }, task, onRetry: assert.fail });
  const raw = JSON.stringify(tree);
  assert.match(raw, /题目已完成，正在等待成卷排版/); assert.match(raw, /尚未生成排版文件/);
  assert.doesNotMatch(raw, /学生试卷草稿已生成|100%|animate-spin|anim-breath|anim-scan/);
  assert.equal(treeNodes(tree, 'button').length, 0);
  assert.doesNotMatch(JSON.stringify(render({ task })), /学生试卷草稿已生成|100%/);
  assert.match(JSON.stringify(render({ workflow: blocked, task })), /出卷已阻塞/);
});
