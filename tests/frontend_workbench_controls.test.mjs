import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

function harness(overrides = {}) {
  const hooks = [], calls = []; let cursor = 0, reloads = 0;
  const React = { useState(value) { const index = cursor++; if (!(index in hooks)) hooks[index] = value;
    return [hooks[index], next => { hooks[index] = typeof next === 'function' ? next(hooks[index]) : next; }]; } };
  const { WorkbenchControls } = loadMentionModule('WorkbenchControls', { react: React,
    '../../components/WorkbenchSelect': { WorkbenchSelect: 'WorkbenchSelect' },
    './controlRequest': {
      controlRequest: async (...args) => { calls.push(args); return {}; }, readMaterial: async () => ({ text: '材料原文' }),
    } });
  const snapshot = { session_id: 's', version: 7, messages: [{ id: 'm', role: 'user', text: '原要求', attachments: [{ asset_id: 'a' }] }],
    files: [{ id: 'a', name: '要求.docx', kind: 'original', status: 'READY', source_purpose: 'supplementary' }],
    controls: { can_interrupt: true, pending: false, can_edit: true, edit_reason: '', interrupt_reason: '', ...overrides } };
  const props = { snapshot, busy: false, role: 'teacher', onReload: async () => { reloads++; } };
  const render = () => { cursor = 0; return WorkbenchControls(props); };
  const find = (type, label) => treeNodes(render(), type).find(n => n.props['aria-label'] === label || n.props.ariaLabel === label || n.props.children === label);
  return { props, render, calls, find, reloads: () => reloads };
}
test('interrupt uses dedicated operation and reloads without generation or auto retry', async () => {
  const h = harness(); await h.find('button', '中断当前任务').props.onClick();
  await new Promise(r => setImmediate(r));
  assert.deepEqual(h.calls[0], [{ session_id: 's', version: 7 }, 'interrupt', undefined]); assert.equal(h.reloads(), 1);
});
test('pending or unsupported state has disabled editing, read-only reconciliation remains explicit', () => {
  const h = harness({ can_edit: false, pending: true, can_interrupt: false, edit_reason: '请先等终态' });
  assert.equal(h.find('button', '编辑要求与材料').props.disabled, true);
  assert.equal(h.find('button', '中断当前任务').props.disabled, true);
  assert.ok(h.find('button', '核对中断结果（不重发）')); assert.equal(h.calls.length, 0);
});
test('edit captures base version, preserves file identity, switches purpose and saves without authorizing model', async () => {
  const h = harness(); h.find('button', '编辑要求与材料').props.onClick();
  h.find('textarea', '修订命题要求').props.onChange({ target: { value: '修订后的要求' } });
  h.find('WorkbenchSelect', '修订附件用途 要求.docx').props.onChange('template');
  h.props.snapshot.version = 8;
  treeNodes(h.render(), 'form')[0].props.onSubmit({ preventDefault() {} });
  await new Promise(r => setImmediate(r));
  assert.equal(h.calls[0][0].version, 7);
  assert.deepEqual(h.calls[0][2], { message_id: 'm', text: '修订后的要求', files: [{ id: 'a', purpose: 'template', material_text: '' }] });
  assert.equal(h.calls[0][1], 'input-revisions');
});
test('saved revision requires a separate explicit model confirmation; reviewer cannot mutate', () => {
  const h = harness({ revision: { id: 'revision', status: 'DRAFT' } });
  assert.ok(h.find('button', '确认修改并重新解析（调用模型）')); assert.equal(h.calls.length, 0);
  h.props.role = 'reviewer'; assert.equal(h.find('button', '中断当前任务').props.disabled, true);
  assert.equal(h.find('button', '编辑要求与材料').props.disabled, true);
});
