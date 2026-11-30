import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const source = readFileSync(new URL('../apps/web/src/pages/conversation/useConversation.ts', import.meta.url), 'utf8');
const code = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText;
const retryExports = {};
const retrySource = readFileSync(new URL('../apps/web/src/pages/conversation/semanticRetryRequest.ts', import.meta.url), 'utf8');
new Function('exports', ts.transpileModule(retrySource, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText)(retryExports);
const generationRetryExports = {};
const generationRetrySource = readFileSync(new URL('../apps/web/src/pages/conversation/failedGenerationRetryRequest.ts', import.meta.url), 'utf8');
new Function('require', 'exports', ts.transpileModule(generationRetrySource, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
} }).outputText)(() => retryExports, generationRetryExports);
const equal = (left, right) => left && left.length === right.length && left.every((value, index) => Object.is(value, right[index]));

function harness(api) {
  const slots = [], effects = new Map(), pending = new Set();
  let cursor = 0, effectIndex = 0;
  const React = {
    useState(initial) {
      const slot = cursor++;
      if (!(slot in slots)) slots[slot] = initial;
      return [slots[slot], value => { slots[slot] = typeof value === 'function' ? value(slots[slot]) : value; }];
    },
    useRef(initial) { const slot = cursor++; return slots[slot] ||= { current: initial }; },
    useCallback(callback, deps) {
      const slot = cursor++;
      if (!equal(slots[slot]?.deps, deps)) slots[slot] = { callback, deps };
      return slots[slot].callback;
    },
    useEffect(callback, deps) {
      const slot = cursor++;
      if (effectIndex++ === 0) return; // Exercise explicit load; omit automatic mount load.
      const previous = effects.get(slot);
      if (!equal(previous?.deps, deps)) {
        effects.set(slot, { callback, deps, cleanup: previous?.cleanup }); pending.add(slot);
      }
    },
  };
  const sender = loadMentionModule('conversationSend', { '../../lib/api': { api } });
  const purposes = loadMentionModule('useUploadPurposes', { react: React });
  const exports = {};
  new Function('require', 'exports', code)(name => name === 'react' ? React
    : name === './conversationSend' ? sender
    : name === './useUploadPurposes' ? purposes
    : name === './semanticRetryRequest' ? retryExports
    : name === './failedGenerationRetryRequest' ? generationRetryExports
    : name === './CompletionRetryAction' ? { canRetryCompletion: () => false }
    : name === './completionRetryRequest' ? { completionRetryPending: () => false, completionRetryOperation: () => async () => ({}) } : { api }, exports);
  const render = () => { cursor = 0; effectIndex = 0; return exports.useConversation(); };
  const commit = () => {
    const state = render();
    for (const slot of pending) { const effect = effects.get(slot); effect.cleanup?.(); effect.cleanup = effect.callback(); }
    pending.clear(); return state;
  };
  return { render, commit };
}

test('successful explicit load restores a closed SSE connection without resending and ordinary snapshots retain the connection', async () => {
  const previousWindow = globalThis.window, previousEvents = globalThis.EventSource;
  const connections = [], calls = [];
  globalThis.window = { location: { href: 'http://local/workbench' }, history: { replaceState() {} } };
  globalThis.EventSource = class {
    constructor(url) { this.url = url; this.closed = false; connections.push(this); }
    close() { this.closed = true; }
    addEventListener() {}
  };
  let snapshot = { session_id: 's1', version: 6, messages: [], files: [],
    task: { id: 'same-task', status: 'RUNNING' }, workflow: { stage: 'generating' } };
  let fail = false;
  const api = {
    getWorkbenchSession: async () => { calls.push('GET snapshot'); if (fail) throw new Error('500'); return snapshot; },
    getWorkbenchSessions: async () => { calls.push('GET list'); return { items: [] }; },
    workbenchUrl: path => `/v1/workbench/${path}`,
  };
  const settle = async () => { for (let index = 0; index < 5; index++) await Promise.resolve(); };
  try {
    const state = harness(api);
    await state.render().load('s1'); state.commit();
    assert.equal(connections.length, 1);
    connections[0].onerror();
    assert.equal(connections[0].closed, true);
    assert.match(state.render().error, /连接中断/);
    snapshot = { ...snapshot, version: 7 };
    await state.render().load(); state.commit();
    assert.equal(connections.length, 2);
    assert.equal(connections[1].closed, false);
    assert.equal(state.render().error, '');
    snapshot = { ...snapshot, version: 8 };
    connections[1].onmessage(); await settle(); state.commit();
    assert.equal(state.render().snapshot.version, 8);
    assert.equal(connections.length, 2);
    fail = true;
    await state.render().load(); state.commit();
    assert.equal(connections.length, 2);
    assert.equal(state.render().error, '500');
    fail = false; snapshot = { ...snapshot, version: 9, task: { id: 'same-task', status: 'COMPLETED' }, workflow: { stage: 'completed' } };
    await state.render().load(); state.commit();
    assert.equal(connections.length, 2);
    assert.equal(connections[1].closed, true);
    assert.ok(calls.every(call => call.startsWith('GET ')));
  } finally {
    if (previousWindow === undefined) delete globalThis.window; else globalThis.window = previousWindow;
    if (previousEvents === undefined) delete globalThis.EventSource; else globalThis.EventSource = previousEvents;
  }
});

test('422 keeps its validation reason without claiming a refresh or asking for blind retry', async () => {
  const previousWindow = globalThis.window;
  globalThis.window = { location: { href: 'http://local/workbench' }, history: { replaceState() {} } };
  const snapshot = { session_id: 's1', version: 6, messages: [], files: [] };
  let reads = 0;
  const state = harness({
    getWorkbenchSession: async () => { reads++; return snapshot; },
    getWorkbenchSessions: async () => ({ items: [] }),
    submitWorkbenchGuidance: async () => { throw Object.assign(new Error('题型待核对'), { status: 422 }); },
  });
  try {
    await state.render().load('s1');
    await state.render().submitGuidance({});
    assert.equal(state.render().error, '题型待核对');
    assert.equal(reads, 1);
  } finally { globalThis.window = previousWindow; }
});

test('layout preparation remains read-only active until a terminal snapshot closes SSE', async () => {
  const previousWindow = globalThis.window, previousEvents = globalThis.EventSource;
  const connections = [];
  globalThis.window = { location: { href: 'http://local/workbench' }, history: { replaceState() {} } };
  globalThis.EventSource = class { constructor() { this.closed = false; connections.push(this); }
    close() { this.closed = true; } addEventListener() {} };
  let snapshot = { session_id: 's1', version: 26, messages: [], files: [], task: { status: 'COMPLETED' },
    workflow: { stage: 'specification' }, reference_layout: { status: 'PREPARING', job_status: 'QUEUED' } };
  const state = harness({ getWorkbenchSession: async () => snapshot, getWorkbenchSessions: async () => ({ items: [] }),
    workbenchUrl: path => `/v1/workbench/${path}` });
  const settle = async () => { for (let index = 0; index < 5; index++) await Promise.resolve(); };
  try {
    await state.render().load('s1'); state.commit();
    assert.equal(connections.length, 1);
    snapshot = { ...snapshot, version: 27, reference_layout: { status: 'FAILED', job_status: 'FAILED', error: 'safe failure' } };
    connections[0].onmessage(); await settle(); state.commit();
    assert.equal(state.render().snapshot.reference_layout.status, 'FAILED');
    assert.equal(connections[0].closed, true);
    assert.ok(connections.every(connection => connection.closed));
  } finally {
    if (previousWindow === undefined) delete globalThis.window; else globalThis.window = previousWindow;
    if (previousEvents === undefined) delete globalThis.EventSource; else globalThis.EventSource = previousEvents;
  }
});

test('explicit generation resume bypasses chat and uses exam id even when session task was lost', async () => {
  const previousWindow = globalThis.window;
  globalThis.window = { location: { href: 'http://local/workbench' }, history: { replaceState() {} } };
  const calls = [];
  let fail = false;
  const snapshot = { session_id: 'session', exam_id: 'exam', version: 21, messages: [], files: [],
    task: null, workflow: { stage: 'reconciling', generation_job_id: 'generation-original' },
    capabilities: { can_message: true } };
  const state = harness({
    getWorkbenchSession: async () => { calls.push('GET'); return snapshot; },
    getWorkbenchSessions: async () => ({ items: [] }),
    resumeGenerationJob: async id => { calls.push(`RESUME ${id}`); if (fail) throw new Error('resume rejected'); },
    sendWorkbenchMessage: async () => { throw new Error('Must not dispatch chat'); },
  });
  try {
    await state.render().load('session');
    await state.render().resumeGeneration();
    assert.deepEqual(calls, ['GET', 'RESUME exam', 'GET']);
    fail = true;
    await state.render().resumeGeneration();
    assert.equal(state.render().error, 'resume rejected');
    assert.deepEqual(calls, ['GET', 'RESUME exam', 'GET', 'RESUME exam']);
  } finally { globalThis.window = previousWindow; }
});

test('real hook text and existing references send without pending files; unknown response keeps draft', async () => {
  const oldWindow = globalThis.window;
  globalThis.window = { location: { href: 'http://local/workbench' }, history: { replaceState() {} } };
  const snapshot = { session_id: 's', exam_id: 'e', version: 1, messages: [],
    files: [{ id: 'original', kind: 'original', status: 'READY' }], capabilities: { can_message: true } };
  const sent = []; let fail = false;
  const state = harness({ getWorkbenchSession: async () => snapshot, getWorkbenchSessions: async () => ({ items: [] }),
    sendWorkbenchMessage: async (_id, body) => { sent.push(body); if (fail) throw new Error('network unknown'); return snapshot; } });
  try {
    await state.render().load('s'); await state.render().send('plain');
    assert.equal(sent[0]?.text, 'plain');
    await state.render().send('参考 @original', { referenced_file_ids: ['original'] });
    assert.deepEqual(sent[1].referenced_file_ids, ['original']);
    fail = true; state.render().setText('preserve'); await state.render().send();
    assert.equal(state.render().text, 'preserve'); const key = sent.at(-1).message_id;
    await state.render().send(); assert.equal(sent.at(-1).message_id, key);
  } finally { globalThis.window = oldWindow; }
});
