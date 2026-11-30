import test from 'node:test';
import assert from 'node:assert/strict';
import { previewArtifact, waitForPreview, downloadPreview } from '../apps/web/src/lib/draftPreview.ts';
const artifact = (status, extra = {}) => ({ artifact_id: 'new', status, content_revision: 2, ...extra });
const paper = (...artifacts) => ({ content: { revision: 2 }, artifacts });
test('waits for exactly the newly requested file, not an older READY file', async () => {
  let reads = 0;
  const ready = artifact('READY', { download_url: '/new' });
  const result = await waitForPreview(paper(artifact('QUEUED'), artifact('READY', { artifact_id: 'old' })),
    'new', async () => { reads++; return paper(ready); }, async () => {});
  assert.equal(reads, 1);
  assert.equal(result.artifacts[0].download_url, '/new');
});
test('rejects expired content and missing artifacts', () => {
  assert.throws(() => previewArtifact(paper(artifact('READY', {content_revision: 1})), 'new'), /过期/);
  assert.throws(() => previewArtifact(paper(), 'new'), /找不到/);
});
test('failed generation preserves the server reason', async () => {
  await assert.rejects(waitForPreview(paper(artifact('FAILED', {error: '字体渲染失败'})), 'new', async () => {}), /字体渲染失败/);
});
test('timeout never resubmits and offers existing files', async () => {
  let reads = 0;
  await assert.rejects(waitForPreview(paper(artifact('BUILDING')), 'new', async () => { reads++; return paper(artifact('BUILDING')); }, async () => {}, 2), /未自动重新生成/);
  assert.equal(reads, 2);
});
test('network failure is surfaced rather than polling forever', async () => {
  await assert.rejects(waitForPreview(paper(artifact('QUEUED')), 'new', async () => { throw new Error('offline'); }, async () => {}), /offline/);
});
test('download HTTP errors do not save an error body as a document', async t => {
  const original = globalThis.fetch;
  t.after(() => { globalThis.fetch = original; });
  globalThis.fetch = async () => ({ok:false});
  await assert.rejects(downloadPreview('/file', '试卷.pdf'), /下载失败/);
});
