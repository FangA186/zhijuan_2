import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const question = id => ({ public: { local_id: id, kind: 'short_answer', prompt: [{ type: 'text', text: id }],
  options: [], children: [], score_x100: 100, material_ids: [], answer_space_lines: 1 },
  private: { answers: [{ answer_text: 'PRIVATE_ANSWER' }] }, edit_revision: `read-${id}` });

// This hook harness exercises the editor handlers without a browser or model call.
function editorHarness(api, onSaved) {
  const state = [[question('q1'), question('q2')], { q1: { overall_status: 'PASS' }, q2: { overall_status: 'PASS' } }, 'q1'];
  const refs = [];
  let cursor = 0;
  let refCursor = 0;
  const React = { createElement: (type, props, ...children) => ({ type, props: { ...props, children } }),
    useState(initial) {
      const slot = cursor++;
      if (!(slot in state)) state[slot] = typeof initial === 'function' ? initial() : initial;
      return [state[slot], value => { state[slot] = typeof value === 'function' ? value(state[slot]) : value; }];
    },
    useRef(initial) { const slot = refCursor++; return refs[slot] ||= { current: initial }; }, useEffect() {} };
  const source = readFileSync(new URL('../apps/web/src/pages/ExamEditor.tsx', import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React } }).outputText;
  const require = name => {
    if (name === 'react') return { ...React, default: React };
    if (name === '../lib/api') return { api };
    if (name === '../lib/projection') return { makePublicProjection: candidate => candidate.public };
    if (name === 'lucide-react') return {};
    const component = name.split('/').at(-1);
    return { [component]: component };
  };
  const exports = {};
  new Function('require', 'exports', code)(require, exports);
  const render = () => { cursor = 0; refCursor = 0; return exports.ExamEditor({ spec: { sections: [] }, onSaved }); };
  const find = (node, type) => {
    if (!node || typeof node !== 'object') return null;
    if (node.type === type) return node;
    for (const child of node.props?.children?.flat(Infinity) || []) { const match = find(child, type); if (match) return match; }
    return null;
  };
  return { state, render, canvas: () => find(render(), 'ExamEditorCanvas').props,
    list: () => find(render(), 'ExamEditorQuestionList').props, find };
}

test('saving one question does not restore old checks for another locally edited question', async () => {
  const editor = editorHarness({ updateCandidate: async candidate => ({ ...candidate, edit_revision: 'saved' }),
    getValidationRecords: async () => ({ q1: { overall_status: 'PASS' }, q2: { overall_status: 'REVIEW' } }) });
  editor.canvas().onPromptChange('unsaved-q1');
  editor.list().onSelect('q2');
  await editor.canvas().onSave();
  assert.equal(editor.list().validationRecords.q1, undefined);
  assert.equal(editor.list().validationRecords.q2.overall_status, 'REVIEW');
  assert.equal(editor.state[0][0].public.prompt[0].text, 'unsaved-q1');
});

test('save rejection unlocks editing, retains text and leaves checks invalid', async () => {
  const editor = editorHarness({ updateCandidate: async () => { throw new Error('HTTP 412'); } });
  editor.canvas().onPromptChange('keep-local-text');
  await editor.canvas().onSave();
  assert.equal(editor.canvas().isSaving, false);
  assert.equal(editor.state[0][0].public.prompt[0].text, 'keep-local-text');
  assert.equal(editor.list().validationRecords.q1, undefined);
  assert.match(JSON.stringify(editor.render()), /HTTP 412.*本地修改已保留/);
});

test('successful save installs the new revision and a failed validation refresh cannot retain old PASS', async () => {
  let parentCandidate;
  const editor = editorHarness({ updateCandidate: async candidate => ({ ...candidate, edit_revision: 'new-token' }),
    getValidationRecords: async () => { throw new Error('validation unavailable'); } }, candidate => { parentCandidate = candidate; });
  await editor.canvas().onSave();
  assert.equal(editor.state[0][0].edit_revision, 'new-token');
  assert.equal(parentCandidate.edit_revision, 'new-token');
  assert.equal(editor.list().validationRecords.q1, undefined);
  assert.equal(editor.canvas().isSaving, false);
  assert.match(JSON.stringify(editor.render()), /题面已保存，但刷新检查/);
});

test('regenerating one question preserves another question local text and expired checks', async () => {
  const editor = editorHarness({ regenerateQuestion: async () => ({ ...question('q2'), edit_revision: 'regenerated' }),
    getValidationRecords: async () => ({ q1: { overall_status: 'PASS' }, q2: { overall_status: 'REVIEW' } }) });
  editor.canvas().onPromptChange('unsaved-q1');
  editor.list().onSelect('q2');
  await editor.canvas().onRegenerate();
  assert.equal(editor.state[0][0].public.prompt[0].text, 'unsaved-q1');
  assert.equal(editor.list().validationRecords.q1, undefined);
  assert.equal(editor.state[0][1].edit_revision, 'regenerated');
});

test('student preview unmounts all answer, solver and checker evidence', () => {
  const editor = editorHarness({});
  const buttons = editor.render().props.children[0].props.children[1].props.children;
  buttons[0].props.onClick();
  assert.equal(editor.find(editor.render(), 'ExamEditorEvidence'), null);
  assert.deepEqual(editor.canvas().candidate.private.answers, []);
});
