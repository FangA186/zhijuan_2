import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const source = readFileSync(new URL('../apps/web/src/pages/conversation/useConversation.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText;
const retryExports = {};
new Function('exports', ts.transpileModule(readFileSync(new URL('../apps/web/src/pages/conversation/semanticRetryRequest.ts', import.meta.url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText)(retryExports);
const generationRetryExports = {};
new Function('require', 'exports', ts.transpileModule(readFileSync(new URL('../apps/web/src/pages/conversation/failedGenerationRetryRequest.ts', import.meta.url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText)(() => retryExports, generationRetryExports);
const previousWindow = globalThis.window;
const previousEventSource = globalThis.EventSource;
globalThis.window = { location: { href: 'http://local/workbench' }, history: { replaceState() {} } };
const snapshot = { session_id: 's1', version: 4, messages: [], files: [], capabilities: { can_message: true, can_upload: true } };

function createState(api) {
  const slots = [];
  const effects = [];
  let cursor = 0;
  const React = {
    useState(initial) { const index = cursor++; if (!(index in slots)) slots[index] = initial; return [slots[index], value => { slots[index] = typeof value === 'function' ? value(slots[index]) : value; }]; },
    useRef(initial) { const index = cursor++; return slots[index] ||= { current: initial }; },
    useCallback(fn) { cursor++; return fn; },
    useEffect(effect) { cursor++; effects.push(effect); },
  };
  const purposeExports = {};
  const compile = name => ts.transpileModule(readFileSync(new URL('../apps/web/src/pages/conversation/' + name + '.ts', import.meta.url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  new Function('exports', compile('uploadPurposeSelection'))(purposeExports);
  const purposeHook = {};
  new Function('require', 'exports', compile('useUploadPurposes'))(name => name === 'react' ? React : purposeExports, purposeHook);
  const sendExports = {};
  const sendCode = ts.transpileModule(readFileSync(new URL('../apps/web/src/pages/conversation/conversationSend.ts', import.meta.url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  new Function('require', 'exports', sendCode)(name => name === './uploadPurposeSelection' ? purposeExports : ({ api }), sendExports);
  const exports = {};
  new Function('require', 'exports', code)((name) => name === 'react' ? React : name === '../../lib/api' ? { api } : name === './useUploadPurposes' ? purposeHook : name === './conversationSend' ? sendExports : name === './semanticRetryRequest' ? retryExports : name === './failedGenerationRetryRequest' ? generationRetryExports
  : name === './CompletionRetryAction' ? { canRetryCompletion: () => false }
  : name === './completionRetryRequest' ? { completionRetryPending: () => false,
    completionRetryOperation: () => async () => ({}) } : {}, exports);
  const render = () => { cursor = 0; effects.length = 0; return exports.useConversation(); };
  return { render, subscribe: () => effects[1]() };
}

async function loaded(api) {
  const harness = createState(api);
  let state = harness.render();
  await state.load('s1');
  state = harness.render();
  return { state, render: harness.render, subscribe: harness.subscribe };
}

const file = { name: 'ref.pdf', size: 3, lastModified: 1, arrayBuffer: async () => new Uint8Array([1, 2, 3]).buffer };
try {
  let uploads = [];
  let messages = [];
  let api = { getWorkbenchSession: async () => snapshot, getWorkbenchSessions: async () => ({ items: [] }),
    uploadWorkbenchFiles: async (...args) => { uploads.push(args); return snapshot; },
    sendWorkbenchMessage: async (...args) => { messages.push(args); return snapshot; } };
  let test = await loaded(api);
  test.state.setFiles([file]); test.state.setText('');
  await test.render().send();
  assert.equal(uploads.length, 1); assert.equal(uploads[0][4], ''); assert.equal(messages.length, 0);

  uploads = []; messages = [];
  test = await loaded(api);
  test.state.setFiles([file]); test.state.setText('按课文范围');
  await test.render().send();
  assert.equal(uploads.length, 1); assert.equal(uploads[0][4], '按课文范围'); assert.equal(messages.length, 0);

  test = await loaded(api);
  test.state.setText('规划试卷');
  await test.render().send();
  assert.equal(messages.length, 1); assert.equal(uploads.length, 1);

  const keys = [];
  let calls = 0;
  api = { getWorkbenchSession: async () => snapshot, getWorkbenchSessions: async () => ({ items: [] }),
    uploadWorkbenchFiles: async (...args) => { keys.push(args[3]); calls++; if (calls === 1) throw new Error('断线'); return snapshot; },
    sendWorkbenchMessage: async () => snapshot };
  test = await loaded(api);
  test.state.setFiles([file]); test.state.setText('保留要求');
  await test.render().send();
  assert.equal(test.render().files.length, 1); assert.equal(test.render().text, '保留要求');
  await test.render().send();
  assert.deepEqual(keys[0], keys[1]); assert.equal(test.render().files.length, 0); assert.equal(test.render().text, '');
  let release;
  const delayed = { ...file, arrayBuffer: () => new Promise(resolve => { release = resolve; }) };
  uploads = [];
  test = await loaded({ ...api, uploadWorkbenchFiles: async (...args) => { uploads.push(args); return snapshot; } });
  test.state.setFiles([delayed]); test.state.setText('保留引用 @ref.pdf');
  const initial = test.render();
  const sending = initial.send('保留引用 @ref.pdf', { referenced_upload_indexes: [0] });
  assert.equal(test.render().busy, true, 'file hashing must already disable mutations');
  await initial.send();
  assert.equal(uploads.length, 0, 'duplicate Enter cannot race hashing');
  test.state.setFiles([]); // Even a stale callback cannot change the frozen submission.
  release(new Uint8Array([1, 2, 3]).buffer); await sending;
  assert.equal(uploads.length, 1); assert.equal(uploads[0][1][0], delayed);
  assert.deepEqual(uploads[0][5], { referenced_upload_indexes: [0] });
  let stream;
  globalThis.EventSource = class {
    constructor() { stream = this; this.closed = false; }
    addEventListener() {}
    close() { this.closed = true; }
  };
  let observed = { ...snapshot, task: { id: 'plan', status: 'COMPLETED' }, workflow: { stage: 'planning' } };
  let admissions = 0;
  test = await loaded({ getWorkbenchSession: async () => observed,
    getWorkbenchSessions: async () => ({ items: [] }), workbenchUrl: path => `http://local/${path}`,
    sendWorkbenchMessage: async () => { admissions++; throw new Error('unexpected write'); } });
  const unsubscribe = test.subscribe();
  assert.ok(stream, 'planner completion must not stop watching its authorized continuation');
  observed = { ...observed, task: { id: 'generation', status: 'COMPLETED' }, workflow: { stage: 'rendering' } };
  stream.onmessage(); await new Promise(resolve => setImmediate(resolve));
  assert.equal(stream.closed, false, 'finished questions must still wait for rendered files');
  observed = { ...observed, workflow: { stage: 'completed' }, files: [{ id: 'student-pdf' }] };
  stream.onmessage(); await new Promise(resolve => setImmediate(resolve));
  assert.equal(stream.closed, true);
  assert.equal(test.render().snapshot.files[0].id, 'student-pdf');
  assert.equal(admissions, 0);
  unsubscribe();
  console.log('PASS: unified send, same-key retry, and read-only continuation through final files');
} finally {
  if (previousWindow === undefined) delete globalThis.window; else globalThis.window = previousWindow;
  if (previousEventSource === undefined) delete globalThis.EventSource; else globalThis.EventSource = previousEventSource;
}
