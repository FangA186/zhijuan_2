import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = path => readFileSync(path, 'utf8');

test('topbar keeps one history entry and drops new-paper plus and role switch', () => {
  const source = read('apps/web/src/pages/conversation/WorkbenchTopbar.tsx');
  assert.match(source, /历史试卷/);
  assert.match(source, /重新读取工作台状态/);
  assert.doesNotMatch(source, /aria-label="新建试卷"/);
  assert.doesNotMatch(source, /当前角色视图/);
  assert.doesNotMatch(source, /from 'lucide-react'[\s\S]*\bPlus\b/);
  assert.doesNotMatch(source, /wb-role/);
});

test('records trigger is not a duplicate history clock', () => {
  const source = read('apps/web/src/pages/conversation/DraftFlowUtilities.tsx');
  assert.match(source, /aria-label="操作与记录"/);
  assert.match(source, /MoreHorizontal/);
  assert.doesNotMatch(source, /\bHistory\b/);
});

test('role stays teacher so a stale reviewer selection cannot lock the page', () => {
  const source = read('apps/web/src/pages/conversation/useComposerResume.ts');
  assert.match(source, /useWorkbenchRole[\s\S]*useState<UserRole>\('teacher'\)/);
  assert.match(source, /sessionStorage\.setItem\('workbench-role','teacher'\)/);
  assert.doesNotMatch(source, /value==='reviewer' \|\| value==='admin'/);
});

test('new-paper capability remains in the history sidebar', () => {
  const source = read('apps/web/src/pages/conversation/ConversationHistory.tsx');
  assert.match(source, /新建试卷/);
});

test('exam workbench topbar provides homepage return via brand link and back link', () => {
  const source = read('apps/web/src/pages/conversation/WorkbenchTopbar.tsx');
  assert.match(source, /<a href="\/" className="wb-brand"/);
  assert.match(source, /<a className="wb-ppt-link" href="\/">[\s\S]*返回首页<\/a>/);
});

test('syncSessionUrl pushes history when leaving homepage and replaces within a session', async () => {
  const { loadMentionModule } = await import('./frontend_file_mentions_harness.mjs');
  const { syncSessionUrl } = loadMentionModule('sessionUrlHistory');
  const ops = [];
  const hist = {
    state: { k: 1 },
    pushState: (_s, _t, url) => ops.push(['push', String(url)]),
    replaceState: (_s, _t, url) => ops.push(['replace', String(url)]),
  };
  assert.equal(syncSessionUrl('sess-1', { href: 'http://localhost:3000/' }, hist), 'push');
  assert.equal(syncSessionUrl('sess-1', { href: 'http://localhost:3000/?session=sess-1' }, hist), 'replace');
  assert.deepEqual(ops, [
    ['push', 'http://localhost:3000/?session=sess-1'],
    ['replace', 'http://localhost:3000/?session=sess-1'],
  ]);
});
