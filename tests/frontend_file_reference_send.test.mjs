import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';

const compile = path => ts.transpileModule(readFileSync(new URL(path, import.meta.url), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const purpose = {};
new Function('exports', compile('../apps/web/src/pages/conversation/uploadPurposeSelection.ts'))(purpose);
const pendingBytes = {};
new Function('exports', compile('../apps/web/src/pages/conversation/pendingAttachmentBytes.ts'))(pendingBytes);
const sender = {};
const calls = [];
const api = { saveDraftRequirements: async (...args)=>calls.push(['requirements',...args]), uploadWorkbenchFiles: async (...args) => calls.push(['upload', ...args]),
  sendWorkbenchMessage: async (...args) => calls.push(['message', ...args]) };
new Function('require', 'exports', compile('../apps/web/src/pages/conversation/conversationSend.ts'))(name => name === './uploadPurposeSelection' ? purpose : name === './pendingAttachmentBytes' ? pendingBytes : { api }, sender);
const snapshot = { session_id: 's', exam_id: 'e', version: 7,
  files: [{ id: 'original', kind: 'original', status: 'READY', session_id: 's', exam_id: 'e' },
    { id: 'foreign', kind: 'original', status: 'READY', session_id: 'other' },
    { id: 'result', kind: 'generated', status: 'READY' }, { id: 'failed', kind: 'original', status: 'FAILED' }],
  capabilities: { can_upload: true, can_message: true } };
const files = [{ name: 'scope.pdf', size: 3, arrayBuffer: async () => new Uint8Array([1, 2, 3]).buffer }];

test('selected existing and pending files reach the exact submission; empty refs preserve old argument shape', async () => {
  let signature;
  const mutate = async (_kind, value, operation) => { signature = value; await operation('key'); return true; };
  const base = { snapshot, files, role: 'teacher', text: '依照 @scope.pdf', mutate, error: assert.fail };
  await sender.sendConversationDraft({ ...base, refs: {} });
  assert.equal(calls.at(-1).length, 6);
  assert.equal(JSON.parse(signature).length, 3);
  await sender.sendConversationDraft({ ...base, refs: { referenced_file_ids: ['original'], referenced_upload_indexes: [0] } });
  assert.deepEqual(calls.at(-1)[6], { referenced_file_ids: ['original'], referenced_upload_indexes: [0] });
  assert.equal(JSON.parse(signature).length, 4);
  await sender.sendConversationDraft({ ...base, files: [], refs: { referenced_file_ids: ['original'] } });
  assert.equal(calls.at(-1)[0], 'message');
  assert.deepEqual(calls.at(-1)[2].referenced_file_ids, ['original']);
});

test('bad references reject before API or mutation, including bool indices and current generated files', async () => {
  const invalid = [{ referenced_file_ids: ['foreign'] }, { referenced_file_ids: ['result'] },
    { referenced_file_ids: ['failed'] }, { referenced_file_ids: ['missing'] },
    { referenced_file_ids: ['original', 'original'] }, { referenced_upload_indexes: [0, 0] },
    { referenced_upload_indexes: [1] }, { referenced_upload_indexes: [true] }, { referenced_upload_indexes: [-1] }];
  for (const refs of invalid) {
    let error = '';
    const result = await sender.sendConversationDraft({ snapshot, files, refs, role: 'teacher', text: 'test',
      mutate: assert.fail, error: value => { error = value; } });
    assert.equal(result, false); assert.ok(error);
  }
});

test('wire JSON omits empty optional fields and sends real IDs and frozen upload indexes', async () => {
  const exports = {};
  class Parent { baseUrl = 'http://local'; responseJson(response) { return response; } }
  new Function('require', 'exports', compile('../apps/web/src/lib/apiWorkbench.ts'))(() => ({ ApiCurriculumSelection: Parent }), exports);
  const previousFetch = globalThis.fetch, previousReader = globalThis.FileReader;
  const requests = [];
  globalThis.fetch = async (_url, request) => { requests.push(JSON.parse(request.body)); return {}; };
  globalThis.FileReader = class { readAsDataURL() { this.result = 'data:application/pdf;base64,AQID'; this.onload(); } };
  try {
    const client = new exports.ApiWorkbench();
    await client.uploadWorkbenchFiles('s', files, 7, 'key');
    assert.deepEqual(requests.at(-1), { target_version: 7, files: [{ filename: 'scope.pdf', content_base64: 'AQID' }] });
    await client.uploadWorkbenchFiles('s', files, 7, 'key', '范围', { referenced_file_ids: ['original'], referenced_upload_indexes: [0] });
    assert.deepEqual(requests.at(-1).referenced_file_ids, ['original']);
    assert.deepEqual(requests.at(-1).referenced_upload_indexes, [0]);
    await client.uploadWorkbenchFiles('s', files, 7, 'key', '', {}, { structure_upload_indexes: [0] });
    assert.deepEqual(requests.at(-1).structure_upload_indexes, [0]);
  } finally { globalThis.fetch = previousFetch; globalThis.FileReader = previousReader; }
});

test('mixed purpose and references share frozen files during asynchronous fingerprinting and change the mutation signature', async () => {
  let release; const waiting = new Promise(resolve => { release = resolve; });
  const image = { name: 'scope.png', size: 1, arrayBuffer: async () => { await waiting; return new Uint8Array([4]).buffer; } };
  const pending = [image, ...files], indexes = [1], refs = { referenced_upload_indexes: [0] };
  let signature;
  const operation = sender.sendConversationDraft({ snapshot, files: pending, role: 'teacher', text: '范围', refs,
    uploadPurpose: { structure_upload_indexes: indexes }, error: assert.fail,
    mutate: async (_kind, value, send) => { signature = value; await send('mixed-key'); return true; } });
  pending.reverse(); indexes[0] = 0; refs.referenced_upload_indexes[0] = 1; release();
  assert.equal(await operation, true);
  assert.equal(calls.at(-1)[2][0], image);
  assert.deepEqual(calls.at(-1)[6], { referenced_upload_indexes: [0] });
  assert.deepEqual(calls.at(-1)[7], { structure_upload_indexes: [1] });
  assert.deepEqual(JSON.parse(signature).at(-1), { structure_upload_indexes: [1] });
  let mutated = false;
  assert.equal(await sender.sendConversationDraft({ snapshot, files, text: '', role: 'teacher', refs: {},
    uploadPurpose: { structure_upload_indexes: [] }, error: () => {}, mutate: async () => { mutated = true; } }), false);
  assert.equal(mutated, false);
});


test('draft-first requirements save references without invoking the command agent',async()=>{
 const before=calls.length;
 await sender.sendConversationDraft({snapshot:{...snapshot,workflow_mode:'draft_first_v1'},files:[],role:'teacher',text:'请生成试卷并参考 @original',refs:{referenced_file_ids:['original']},error:assert.fail,mutate:async(_,__,op)=>{await op('requirements-key');return true;}});
 assert.equal(calls.length,before+1);assert.equal(calls.at(-1)[0],'requirements');
 assert.deepEqual(calls.at(-1).slice(1),['s',7,'请生成试卷并参考 @original',['original'],'requirements-key']);
});
