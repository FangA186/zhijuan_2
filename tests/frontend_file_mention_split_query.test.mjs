import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, miniDOM } from './frontend_file_mentions_harness.mjs';
const dom = loadMentionModule('fileMentionDOM');

test('real IAB split nodes: existing instruction plus standalone @ plus typed Chinese query stays open', () => {
  const env = miniDOM();
  try {
    const root = env.element('div'), prior = env.text('考试范围看 '), at = env.text('@'), query = env.text('范围');
    root.append(prior, at, query); env.caret(query, 2);
    const found = dom.atQuery(root);
    assert.ok(found, 'menu trigger must cross adjacent plain TextNodes');
    assert.equal(found.query, '范围');
    assert.equal(found.range.startContainer, at); assert.equal(found.range.startOffset, 0);
    assert.equal(found.range.endContainer, query); assert.equal(found.range.endOffset, 2);
    assert.equal(prior.nodeValue, '考试范围看 ');
  } finally { env.restore(); }
});
test('range preserves instruction and text after caret while spanning several query nodes', () => {
  const env = miniDOM();
  try {
    const root = env.element('div'), before = env.text('前文 @'), middle = env.text('考'), after = env.text('试范围 后文');
    root.append(before, middle, after); env.caret(after, 3);
    const found = dom.atQuery(root);
    assert.equal(found?.query, '考试范围');
    assert.equal(found.range.startContainer, before); assert.equal(found.range.startOffset, 3);
    assert.equal(found.range.endContainer, after); assert.equal(found.range.endOffset, 3);
    assert.equal(after.nodeValue.slice(found.range.endOffset), ' 后文');
  } finally { env.restore(); }
});
test('node splitting never searches across atomic chips or line boundaries and does not match inline email @', () => {
  const env = miniDOM();
  try {
    for (const divider of ['chip', 'br', 'newline', 'carriage-return']) {
      const root = env.element('div'), at = env.text('前文 @'), query = env.text('范围');
      let barrier;
      if (divider === 'chip') { barrier = env.element('span'); barrier.setAttribute('data-file-mention', 'old'); barrier.contentEditable = 'false'; }
      else barrier = divider === 'br' ? env.element('br') : env.text(divider === 'carriage-return' ? '\r' : '\n');
      root.append(at, barrier, query); env.caret(query, 2);
      assert.equal(dom.atQuery(root), null, divider);
    }
    const root = env.element('div'), before = env.text('name@'), after = env.text('domain');
    root.append(before, after); env.caret(after, 6); assert.equal(dom.atQuery(root), null);
  } finally { env.restore(); }
});

test('Chinese without spaces and Chinese/English punctuation before @ open the menu', () => {
  const env = miniDOM();
  try {
    for (const prefix of ['范围看', '参考文件：', 'reference:', '参考文件,', '范围（']) {
      const root = env.element('div'), before = env.text(prefix + '@'), query = env.text('范围');
      root.append(before, query); env.caret(query, 2);
      const found = dom.atQuery(root); assert.equal(found?.query, '范围', prefix);
      assert.equal(found.range.startContainer, before); assert.equal(found.range.startOffset, prefix.length);
      env.caret(root, root.childNodes.length);
      const elementCaret = dom.atQuery(root); assert.equal(elementCaret?.query, '范围');
      assert.equal(elementCaret.range.endContainer, root);
    }
  } finally { env.restore(); }
});
test('English email local-part characters and consecutive @ remain literal without automatic refs', () => {
  const env = miniDOM();
  try {
    for (const prefix of ['name', 'A', '0', '.', '_', '%', '+', '-', '@', '中文@']) {
      const root = env.element('div'), before = env.text(prefix + '@'), query = env.text('domain');
      root.append(before, query); env.caret(query, 6); assert.equal(dom.atQuery(root), null, prefix);
    }
  } finally { env.restore(); }
});
