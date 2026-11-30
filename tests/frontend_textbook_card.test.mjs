import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('empty textbook card shows a cover stack like the reference card', () => {
  const source = readFileSync('apps/web/src/pages/conversation/DraftRequirementSources.tsx', 'utf8');
  assert.match(source, /wb-textbook-empty/);
  assert.match(source, /wb-stacked-cover/);
  assert.match(source, /aria-label="选择教材"/);
  assert.match(source, /教材库/);
  assert.match(source, /点击封面挑选教材/);
  assert.doesNotMatch(source, /className="wb-material-card wb-textbook-card"/);
  const css = readFileSync('apps/web/src/pages/conversation/textbookStack.css', 'utf8');
  assert.match(css, /\.wb-material-card\.wb-textbook-empty/);
});
