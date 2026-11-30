import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test, { after } from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
import { setupHarness } from './frontend_setup_harness.mjs';

const previousReact = globalThis.React;
globalThis.React = { createElement: (type, props, ...children) => ({ type, props: { ...props, children } }) };
after(() => { if (previousReact === undefined) delete globalThis.React; else globalThis.React = previousReact; });

const source = readFileSync(new URL('../apps/web/src/pages/conversation/conversationFileSelection.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText;
const selection = {};
new Function('require', 'exports', code)(() => ({}), selection);
const structure = { template_id: 'current-template', version: 1, layout: { paper_size: null, columns: null },
  sections: [{ id: 's1', title: '一、基础', questions: [], score_x100: null }],
  unresolved: Array.from({ length: 9 }, (_, index) => ({ field: index ? 'layout.columns' : 'header.title', reason: `source detail ${index}` })) };
const pdf = (id, template_id = 'current-template', version = 1) => ({
  id, template_id, version, kind: 'blank', name: '空白模板.pdf', status: 'READY', media_type: 'application/pdf',
});
const files = [pdf('old-pdf', 'old-template'), pdf('current-pdf'),
  { ...pdf('current-docx'), media_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' },
  pdf('current-newer-pdf')];
const nodes = (node, type) => Array.isArray(node) ? node.flatMap(child => nodes(child, type))
  : node && typeof node === 'object' ? [...(node.type === type ? [node] : []), ...nodes(node.props?.children, type)] : [];
const text = node => node == null ? '' : Array.isArray(node) ? node.map(text).join('')
  : typeof node === 'object' ? text(node.props?.children) : String(node);

test('automatic selection prefers latest current template and version PDF over same-version historical files and DOCX', () => {
  assert.equal(selection.preferredFile(files, structure).id, 'current-newer-pdf');
  assert.equal(selection.matchesStructure(files[0], structure), false);
  assert.equal(selection.matchesStructure(pdf('older-version', 'current-template', 0), structure), false);
  assert.match(selection.fileLabel(files[0], structure), /历史模板 old-temp/);
  assert.match(selection.fileLabel(files[1], structure), /当前模板 current-/);
  assert.match(selection.fileLabel({ ...files[1], template_id: undefined }, structure), /来源待确认/);
});

test('manual historical selection stays available and never displays current structure as that file summary', () => {
  const props = { snapshot: { files, structure, task: { status: 'COMPLETED' },
    capabilities: { can_generate: false, generation_reason: '当前独立会话尚未接通出卷流程。' } } };
  const harness = setupHarness('pages/conversation/ConversationFiles.tsx', 'ConversationFiles', {
    '../../lib/api': { api: {} }, './conversationFileSelection': selection,
    './ConversationStructureSummary': { ConversationStructureSummary: 'StructureSummary' },
    '../../components/WorkbenchSelect': { WorkbenchSelect: 'WorkbenchSelect' },
  }, props);
  const tabs = nodes(harness.render(), 'button');
  tabs.find(tab => text(tab) === '空白模板').props.onClick();
  let tree = harness.render();
  let select = nodes(tree, 'WorkbenchSelect')[0];
  assert.equal(select.props.value, 'current-newer-pdf');
  assert.equal(nodes(tree, 'StructureSummary').length, 1);
  assert.equal(select.props.options.length, 4);
  select.props.onChange('old-pdf');
  tree = harness.render();
  assert.equal(nodes(tree, 'WorkbenchSelect')[0].props.value, 'old-pdf');
  assert.equal(nodes(tree, 'StructureSummary').length, 0);
  assert.match(text(tree), /历史模板或版本/);
  assert.match(text(tree), /空白模板仅含结构，并非成卷/);
  assert.match(text(tree), /当前独立会话尚未接通出卷流程/);
});

test('summary is closed by default, scroll bounded, retains all nine issues and uses readable missing layout text', () => {
  const harness = setupHarness('pages/conversation/ConversationStructureSummary.tsx', 'ConversationStructureSummary', {},
    { structure, taskComplete: true });
  const tree = harness.render();
  assert.equal(tree.type, 'details');
  assert.equal(tree.props.open, undefined);
  assert.match(text(nodes(tree, 'summary')[0]), /9 项待确认/);
  assert.match(nodes(tree, 'div')[0].props.className, /max-h-56.*overflow-y-auto/);
  assert.match(text(tree), /纸张待确认 · 分栏待确认/);
  assert.match(text(tree), /试卷标题/);
  for (let index = 0; index < 9; index++) assert.match(text(tree), new RegExp(`source detail ${index}`));
  const unknown = { ...structure, unresolved: [{ field: 'unknown-field', reason: 'unknown original reason' }] };
  const other = setupHarness('pages/conversation/ConversationStructureSummary.tsx', 'ConversationStructureSummary', {},
    { structure: unknown, taskComplete: true }).render();
  assert.match(text(other), /unknown-field/);
  assert.match(text(other), /unknown original reason/);
});

test('whole sidebar can scroll to a preview with a minimum usable height', () => {
  const harness = setupHarness('pages/conversation/ConversationFiles.tsx', 'ConversationFiles', {
    '../../lib/api': { api: {} }, './conversationFileSelection': selection,
    './ConversationStructureSummary': { ConversationStructureSummary: 'StructureSummary' },
    '../../components/WorkbenchSelect': { WorkbenchSelect: 'WorkbenchSelect' },
  }, { snapshot: { files, structure } });
  const tree = harness.render();
  assert.match(tree.props.className, /overflow-y-auto/);
  assert.ok(nodes(tree, 'div').some(node => /min-h-\[420px\]/.test(node.props.className || '')));
});

test('image preview can use download URL; non-image files never treat DOCX download as preview', () => {
  assert.equal(selection.previewSource({ media_type: 'image/png', download_url: '/v1/image' }), '/v1/image');
  assert.equal(selection.previewSource({ media_type: 'image/jpeg', preview_url: '/preview', download_url: '/download' }), '/preview');
  assert.equal(selection.previewSource(files[2]), null);
  const fileSource = readFileSync(new URL('../apps/web/src/pages/conversation/ConversationFiles.tsx', import.meta.url), 'utf8');
  assert.match(fileSource, /fetch\(trustedUrl\(source\)/);
});

test('generated paper selection binds current session, exam and job without comparing structure version', async () => {
  const generated = (id, job_id, extra = {}) => ({ ...pdf(id), kind: 'generated', version: 8,
    template_id: undefined, session_id: 's1', exam_id: 'e1', job_id, download_url: '/v1/paper', ...extra });
  const generatedFiles = [generated('old-generated', 'old-job'), generated('current-generated', 'current-job', { audience: 'student' }),
    generated('foreign-generated', 'current-job', { exam_id: 'foreign-exam' }),
    generated('wrong-session', 'current-job', { session_id: 'foreign-session' })];
  const snapshot = { session_id: 's1', exam_id: 'e1', files: generatedFiles, structure,
    workflow: { stage: 'completed', summary: '已生成', generation_job_id: 'current-job' } };
  assert.equal(selection.preferredFile(generatedFiles, structure, snapshot).id, 'current-generated');
  assert.equal(selection.preferredFile([...generatedFiles,
    generated('teacher-script', 'current-job', { audience: 'teacher_listening' })], structure, snapshot).id, 'current-generated');
  assert.equal(selection.belongsToSession(generatedFiles[2], snapshot), false);
  assert.equal(selection.belongsToSession(generatedFiles[3], snapshot), false);
  assert.match(selection.fileLabel(generatedFiles[0], structure, snapshot), /本会话历史试卷/);
  assert.doesNotMatch(selection.fileLabel(generatedFiles[1], structure, snapshot), /历史模板|来源待确认/);
  assert.equal(selection.previewSource(generatedFiles[1]), '/v1/paper');
  const harness = setupHarness('pages/conversation/ConversationFiles.tsx', 'ConversationFiles', {
    '../../lib/api': { api: {} }, './conversationFileSelection': selection,
    './ConversationStructureSummary': { ConversationStructureSummary: 'StructureSummary' },
    '../../components/WorkbenchSelect': { WorkbenchSelect: 'WorkbenchSelect' },
  }, { snapshot });
  const tree = await harness.settle();
  assert.equal(nodes(tree, 'WorkbenchSelect')[0].props.value, 'current-generated');
  assert.equal(nodes(tree, 'WorkbenchSelect')[0].props.options.length, 2);
  assert.equal(nodes(tree, 'StructureSummary').length, 0);
  assert.doesNotMatch(text(tree), /与已保存结构.*不对应/);
});
