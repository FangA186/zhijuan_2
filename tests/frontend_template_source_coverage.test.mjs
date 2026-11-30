import test from 'node:test';
import assert from 'node:assert/strict';
import { requiredSourcePageKeys, sourcePageKey } from '../apps/web/src/pages/foolproof-setup/wizard/templateSourceCoverage.ts';

test('source completeness counts each physical original page once across derived previews', () => {
  const pageUrls = Array.from({ length: 13 }, (_, index) => ({
    page: index + 1, url: `/page/${index + 1}`, preview_asset_id: `preview-${index + 1}`,
  }));
  const details = {
    original: { role: 'original', filename: 'source.docx', media_type: 'application/docx', page_urls: pageUrls },
    derived: { role: 'document_pdf', filename: 'converted.pdf', media_type: 'application/pdf', source_asset_id: 'original', page_urls: pageUrls },
    ...Object.fromEntries(pageUrls.map(page => [page.preview_asset_id, { role: 'page_preview', filename: 'page.png', media_type: 'image/png' }])),
    embedded: { role: 'embedded_image', filename: 'figure.png', media_type: 'image/png' },
  };
  const required = requiredSourcePageKeys(details);
  assert.equal(required.length, 13);
  for (const page of pageUrls) {
    const key = sourcePageKey('original', details.original, page.page);
    assert.ok(required.includes(key));
    assert.equal(sourcePageKey('derived', details.derived, page.page), key);
    assert.equal(sourcePageKey(page.preview_asset_id, details[page.preview_asset_id], 1), key);
  }
});

test('trusted source_asset_id keeps derived pages mapped when a preview id is absent', () => {
  const urls = [{ page: 1, url: '/page/1', preview_asset_id: null }];
  const assets = {
    original: { role: 'original', filename: 'source.docx', media_type: 'application/docx', page_urls: urls },
    derived: { role: 'document_pdf', filename: 'generated-name.pdf', media_type: 'application/pdf', source_asset_id: 'original', page_urls: urls },
  };
  const required = requiredSourcePageKeys(assets);
  assert.deepEqual(required, ['source:original:1']);
  assert.equal(sourcePageKey('derived', assets.derived, 1), required[0]);
});
