import assert from 'node:assert/strict';
import test from 'node:test';
import { File } from 'node:buffer';
import { readFileSync } from 'node:fs';
import { loadMentionModule } from './frontend_file_mentions_harness.mjs';
const { clipboardAttachments, pastedAttachmentError } = loadMentionModule('clipboardAttachments');
const { reconcileUploadPurposes, uploadPurposeReason } = loadMentionModule('uploadPurposeSelection');
const calls = [];
const api = {
  uploadWorkbenchFiles: async (...args) => { calls.push(['reference', ...args]); return {}; },
  uploadSupplementaryWorkbenchFiles: async (...args) => { calls.push(['supplementary', ...args]); return {}; },
};
const { sendConversationDraft } = loadMentionModule('conversationSend', { '../../lib/api': { api } });
const file = name => new File(['legacy-content'], name, { type: 'application/msword' });

test('DOC and uppercase DOC clipboard payloads retain bytes/name and pass validation', () => {
  for (const name of ['期中试卷.doc', '材料.DOC']) {
    const original = file(name);
    const { files } = clipboardAttachments({ files: [original], items: [], types: ['Files'], getData: () => name });
    assert.equal(files[0], original);
    assert.equal(pastedAttachmentError([], files), '');
  }
  assert.notEqual(pastedAttachmentError([], [file('伪装.doc.exe')]), '');
  assert.notEqual(pastedAttachmentError([], [new File([], '空.doc')]), '');
});

test('DOC reference plus image supplement uses the same purpose rule as DOCX', () => {
  const paper = file('试卷.doc'), image = file('说明.png');
  const choices = reconcileUploadPurposes([image, paper], new Map());
  assert.equal(choices.get(paper).purpose, 'template');
  assert.equal(choices.get(image).purpose, 'supplementary');
  assert.equal(uploadPurposeReason([image, paper], [1]), '');
  assert.notEqual(uploadPurposeReason([image, paper], [0, 1]), '');
});

test('DOC sends as reference and as supplement to a session with existing reference', async () => {
  const doc = file('试卷.DOC');
  const snapshot = { session_id: 's', version: 1, files: [], capabilities: { can_upload: true } };
  const draft = { snapshot, files: [doc], refs: {}, role: 'teacher', text: '', error: assert.fail,
    uploadPurpose: { structure_upload_indexes: [0] },
    mutate: async (_kind, _sig, run) => { await run('key'); return true; } };
  assert.equal(await sendConversationDraft(draft), true);
  assert.equal(calls.at(-1)[0], 'reference'); assert.equal(calls.at(-1)[2][0], doc);
  snapshot.files = [{ kind: 'original', status: 'READY', source_purpose: 'template' }];
  assert.equal(await sendConversationDraft({ ...draft, uploadPurpose: { structure_upload_indexes: [] } }), true);
  assert.equal(calls.at(-1)[0], 'supplementary'); assert.equal(calls.at(-1)[2][0], doc);
});

test('native file picker advertises DOC alongside DOCX', () => {
  const source = readFileSync('apps/web/src/pages/conversation/ConversationComposer.tsx', 'utf8');
  const accept = source.match(/accept="([^"]+)"/)[1].split(',');
  assert.ok(accept.includes('.doc')); assert.ok(accept.includes('.docx'));
});
