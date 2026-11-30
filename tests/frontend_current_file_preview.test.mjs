import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';
const { ConversationFileCapsule } = loadMentionModule('ConversationFileCapsule', {
  react: { useState: () => [true, () => {}] },
  'lucide-react': Object.fromEntries(['Download','Eye','FileText','ImageIcon','ZoomIn'].map(x => [x,x])),
  '../../lib/api': { api: { resolveTemplateUrl: x => x } },
  './conversationFileSelection': { previewSource: () => '/file.pdf' },
  './attachmentStatus': { attachmentStatus: () => '已保存' },
  './FilePreviewModal': { FilePreviewModal: 'FilePreviewModal' },
});
const render = status => ConversationFileCapsule({file: {id:'file',kind:'generated',name:'学生试卷.pdf',
  status,media_type:'application/pdf',download_url:'/file.pdf'},snapshot:{session_id:'session',files:[]}});
test('a previously open preview disappears when its artifact becomes stale', () => {
  assert.equal(treeNodes(render('READY'),'FilePreviewModal').length,1);
  assert.equal(treeNodes(render('STALE'),'FilePreviewModal').length,0);
  assert.equal(treeNodes(render('STALE'),'a').length,0);
  assert.equal(treeNodes(render('STALE'),'button').length,0);
});
test('current artifact retains preview and download actions', () => {
  const tree=render('READY');
  assert.equal(treeNodes(tree,'button').length,1);
  assert.equal(treeNodes(tree,'a')[0].props.download,'学生试卷.pdf');
});
