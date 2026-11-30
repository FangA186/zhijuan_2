import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
const code = ts.transpileModule(readFileSync(new URL('../apps/web/src/pages/conversation/useConversation.ts', import.meta.url), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const settle = () => new Promise(resolve => setImmediate(resolve));

test('SSE failure keeps GET polling; terminal and disposed effects stop, late data cannot switch sessions', async () => {
  const oldWindow = globalThis.window, oldEvents = globalThis.EventSource;
  const timers = new Map(), streams = [], slots = [], effects = [];
  let index = 0, nextTimer = 0, reads = 0, posts = 0, delayed;
  let observed = { session_id: 's', version: 2, messages: [], files: [], task: { id: 'j', status: 'QUEUED' } };
  globalThis.window = { location: { href: 'http://local' }, history: { replaceState() {} },
    setInterval(callback, milliseconds) { assert.equal(milliseconds, 5000); timers.set(++nextTimer, callback); return nextTimer; },
    clearInterval(id) { timers.delete(id); } };
  globalThis.EventSource = class {
    constructor() { streams.push(this); }
    addEventListener() {}
    close() { this.closed = true; }
  };
  const React = {
    useState(initial) { const i = index++; if (!(i in slots)) slots[i] = initial; return [slots[i], value => { slots[i] = typeof value === 'function' ? value(slots[i]) : value; }]; },
    useRef(initial) { const i = index++; return slots[i] ||= { current: initial }; },
    useEffect(callback) { index++; effects.push(callback); }, useCallback(callback) { index++; return callback; },
  };
  const api = { getWorkbenchSession: async () => { reads++; return delayed ? delayed : observed; },
    getWorkbenchSessions: async () => ({ items: [] }), workbenchUrl: value => value,
    sendWorkbenchMessage: async () => { posts++; throw new Error('unexpected POST'); } };
  const exports = {};
  new Function('require', 'exports', code)(name => name === 'react' ? React : name === '../../lib/api' ? { api }
    : name === './useUploadPurposes' ? { useUploadPurposes: () => ({ uploadPurpose: { structure_upload_indexes: [] } }) }
    : name === './semanticRetryRequest' ? { semanticRetryPending: () => false }
    : name === './failedGenerationRetryRequest' ? { failedGenerationRetryPending: () => false }
    : name === './CompletionRetryAction' ? { canRetryCompletion: () => false }
    : name === './completionRetryRequest' ? { completionRetryPending: () => false,
      completionRetryOperation: () => async () => observed } : {}, exports);
  const render = () => { index = 0; effects.length = 0; return exports.useConversation(); };
  try {
    await render().load('s'); render();
    const dispose = effects[1](); assert.equal(timers.size, 1);
    streams[0].onerror(); assert.equal(streams[0].closed, true);
    observed = { ...observed, task: { id: 'j', status: 'RUNNING' } };
    [...timers.values()][0](); await settle();
    assert.equal(render().snapshot.task.status, 'RUNNING'); assert.equal(render().error, '');
    observed = { ...observed, task: { id: 'j', status: 'COMPLETED' } };
    [...timers.values()][0](); await settle();
    assert.equal(timers.size, 0); assert.equal(posts, 0); assert.ok(reads >= 3); dispose();

    observed = { ...observed, task: { id: 'j2', status: 'RUNNING' } };
    await render().load('s'); render(); const cancel = effects[1]();
    let release; delayed = new Promise(resolve => { release = resolve; });
    [...timers.values()][0](); cancel(); delayed = undefined;
    observed = { session_id: 'other', version: 1, messages: [], files: [], task: null };
    await render().load('other'); release({ session_id: 's', version: 99, messages: [], files: [], task: null }); await settle();
    assert.equal(render().snapshot.session_id, 'other'); assert.equal(timers.size, 0); assert.equal(posts, 0);
  } finally { globalThis.window = oldWindow; globalThis.EventSource = oldEvents; }
});
