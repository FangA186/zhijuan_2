import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('workbench always reads the current job and loads available terminal candidates without starting a job', () => {
  const source = readFileSync(new URL('../apps/web/src/pages/exam-paper/useExamPaperStream.ts', import.meta.url), 'utf8');
  assert.doesNotMatch(source, /if\s*\(!isGenerating\)\s*return/);
  assert.match(source, /getSnapshotAndConnect\(\);/);
  assert.match(source, /if \(TERMINAL_STATUSES.includes\(data.status\)\) \{\s*api.getCandidates\(\)/);
  assert.doesNotMatch(source, /startGenerationJob|\.post\(/);
});
