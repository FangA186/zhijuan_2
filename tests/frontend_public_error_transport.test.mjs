import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', 'apps', 'web', 'src');
const read = (file) => readFileSync(join(root, file), 'utf8');

test('central API response transport normalizes every non-2xx response', () => {
  const api = read('lib/apiBase.ts');
  assert.match(api, /normalizeResponseError\(res\)/);
  assert.match(api, /err\.publicError = publicError/);
  assert.match(api, /err\.status = res\.status/);
});

test('manual API errors use the shared transport and SSE errors normalize the envelope', () => {
  const files = read('lib/apiExamFiles.ts');
  const curriculum = read('lib/apiCurriculum.ts');
  assert.match(files, /await this\.responseJson\(res\)/);
  assert.doesNotMatch(files, /err\.detail \|\| `模板解析服务返回错误/);
  assert.match(curriculum, /await this\.responseJson\(res\)/);
  for (const file of ['pages/exam-paper/useExamPaperStream.ts', 'pages/job-progress/useJobProgressStream.ts']) {
    const stream = read(file);
    assert.match(stream, /normalizePublicErrorEventData\(msgData\)/);
  }
});
