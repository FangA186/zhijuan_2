import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('preview accepts a PDF body even when the server omits the PDF content-type', () => {
  const source = readFileSync('apps/web/src/pages/conversation/FilePreviewModal.tsx', 'utf8');
  assert.match(source, /header\.startsWith\('%PDF-'\)/);
  assert.match(source, /new Blob\(\[blob\], \{type: 'application\/pdf'\}\)/);
});
