import assert from 'node:assert/strict';
import test, { after } from 'node:test';
import { setupHarness } from './frontend_setup_harness.mjs';

const previousReact = globalThis.React;
globalThis.React = { createElement: (type, props, ...children) => ({ type, props: { ...props, children } }) };
after(() => { if (previousReact === undefined) delete globalThis.React; else globalThis.React = previousReact; });
const text = node => node == null ? '' : Array.isArray(node) ? node.map(text).join('')
  : typeof node === 'object' ? text(node.props?.children) : String(node);
const render = workflow => setupHarness('pages/conversation/ConversationWorkflowStatus.tsx', 'ConversationWorkflowStatus', {}, { workflow }).render();

test('workflow displays only server facts and asks for missing specifications in conversation', () => {
  const tree = render({ stage: 'specification', summary: '请补充年级与教材',
    missing_fields: ['spec.grade_label', 'textbook', 'unknown-field'] });
  assert.match(text(tree), /补充出卷规格/);
  assert.match(text(tree), /年级、教材版本、unknown-field/);
  assert.match(text(tree), /请在对话中补充/);
  assert.doesNotMatch(text(tree), /四年级|90 分钟|已确认结构|规划已登记/);
  assert.equal(JSON.stringify(tree).includes('"type":"button"'), false);
});

test('ready and terminal stages preserve server summary and recorded versions', () => {
  assert.match(text(render({ stage: 'ready', summary: '已按当前规格规划', spec_revision: 3,
    confirmed_structure_version: 1, plan_id: 'plan-bound' })), /出卷准备就绪.*规格版本 3.*已确认结构 v1.*规划已登记/);
  assert.match(text(render({ stage: 'completed', summary: '学生卷可预览' })), /试卷已生成.*学生卷可预览/);
  assert.match(text(render({ stage: 'unexpected', summary: '服务说明保留' })), /当前流程状态.*服务说明保留/);
});
