import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, miniDOM, treeNodes } from './frontend_file_mentions_harness.mjs';
const opts = loadMentionModule('fileMentionOptions');
const dom = loadMentionModule('fileMentionDOM');
const file = (name, type = '') => ({ name, type, size: 100 });
const uploaded = (id, overrides = {}) => ({ id, name: id + '.pdf', kind: 'original', status: 'READY', media_type: 'application/pdf', ...overrides });

test('only pending objects and current-session READY originals appear; types share PDF Word image icons', () => {
  const f = file('a.pdf'), key = opts.pendingFileKeys();
  const options = opts.mentionOptions('s', 'exam', [f], [uploaded('own'), uploaded('foreign', { session_id: 'x' }),
    uploaded('foreign-exam', { exam_id: 'x' }), uploaded('generated', { kind: 'generated' }), uploaded('history', { kind: 'blank' }),
    uploaded('pending', { status: 'PENDING' })], key);
  assert.deepEqual(options.map(x => x.group), ['pending', 'uploaded']);
  assert.equal(key(f), options[0].key);
  assert.equal(opts.fileType('a.PDF'), 'pdf'); assert.equal(opts.fileType('a.docx'), 'word');
  assert.equal(opts.fileType('a', 'image/png'), 'image');
  assert.equal(opts.filterMentions(options, 'OWN').length, 1);
  assert.notEqual(opts.mentionOptions('another', 'exam', [], [uploaded('own')], key)[0].key, options[1].key);
});
test('atomic icon chips serialize exact refs; reorder and removal use File identity, not stale numeric indexes', () => {
  const env = miniDOM();
  try {
    const a = file('a.pdf'), b = file('b.docx'), key = opts.pendingFileKeys();
    let options = opts.mentionOptions('s', 'exam', [a, b], [uploaded('up')], key);
    const root = env.element('div'); root.append(env.text('参考 '), dom.createMentionChip(options[1], () => {}),
      env.text(' 和 '), dom.createMentionChip(options[2], () => {}));
    assert.equal(root.querySelectorAll('svg').length, 2);
    let draft = dom.readMentionDraft(root, options, [a, b]);
    assert.deepEqual(draft, { text: '参考 @b.docx 和 @up.pdf', refs: { referenced_file_ids: ['up'], referenced_upload_indexes: [1] } });
    options = opts.mentionOptions('s', 'exam', [b, a], [uploaded('up')], key);
    assert.deepEqual(dom.readMentionDraft(root, options, [b, a]).refs.referenced_upload_indexes, [0]);
    options = opts.mentionOptions('s', 'exam', [a], [uploaded('up')], key);
    assert.equal(dom.pruneMentionChips(root, options), true);
    assert.equal(dom.readMentionDraft(root, options, [a]).text, '参考  和 @up.pdf');
    assert.deepEqual(dom.readMentionDraft(root, options, [a]).refs, { referenced_file_ids: ['up'] });
    const switched = opts.mentionOptions('new', 'new', [], [uploaded('different')], key);
    dom.pruneMentionChips(root, switched);
    assert.deepEqual(dom.readMentionDraft(root, switched, []).refs, {});
  } finally { env.restore(); }
});
test('hostile filename is literal text, pasted markup has no refs, and deleting chip does not remove pending file', () => {
  const env = miniDOM();
  try {
    const pending = file('<img src=x onerror=alert(1)>.pdf'), key = opts.pendingFileKeys();
    const options = opts.mentionOptions('s', 'exam', [pending], [], key), root = env.element('div');
    let changes = 0; const chip = dom.createMentionChip(options[0], () => { changes++; }); root.append(chip);
    assert.equal(chip.contentEditable, 'false'); assert.equal(root.querySelectorAll('img').length, 0);
    assert.equal(dom.readMentionDraft(root, options, [pending]).text, '@' + pending.name);
    const button = chip.querySelectorAll('button')[0]; button.disabled = true; button.dispatch('click');
    assert.equal(changes, 0); button.disabled = false; button.dispatch('click');
    assert.equal(changes, 1); assert.equal(pending.name.endsWith('.pdf'), true);
    root.append(env.text('<span data-file-mention="forged">bad</span>'));
    assert.deepEqual(dom.readMentionDraft(root, options, [pending]).refs, {});
  } finally { env.restore(); }
});
test('typed @ token captures only current text range and keeps chip boundaries atomic', () => {
  const env = miniDOM();
  try {
    const root = env.element('div'), text = env.text('请参考 @试卷'); root.append(text); env.caret(text, text.nodeValue.length);
    const query = dom.atQuery(root); assert.equal(query.query, '试卷'); assert.equal(query.range.startOffset, 4);
    env.caret(text, 2); assert.equal(dom.atQuery(root), null);
    const key = opts.pendingFileKeys(), pending = file('x.pdf'), option = opts.mentionOptions('s', 's', [pending], [], key)[0];
    const chip = dom.createMentionChip(option, () => {}), separator = env.text(' '); root.replaceChildren(chip, separator);
    env.caret(separator, 1); assert.equal(dom.removeAdjacentChip(root, true), true);
    assert.deepEqual(dom.readMentionDraft(root, [option], [pending]).refs, {});
  } finally { env.restore(); }
});
test('menu is separated into two sources, pointer selection preserves caret and does not send', () => {
  const { FileMentionPopup } = loadMentionModule('FileMentionPopup');
  const a = file('a.pdf'), key = opts.pendingFileKeys(), items = opts.mentionOptions('s', 'e', [a], [uploaded('up')], key);
  let selected = null, prevented = false, added = 0;
  const tree = FileMentionPopup({ id: 'menu', items, selected: 1, choose: item => { selected = item; }, canUpload: true, onAdd: () => { added++; } });
  const groups = treeNodes(tree, 'div').filter(x => x.props.role === 'group');
  assert.deepEqual(groups.map(x => x.props['aria-label']), ['待发送附件', '本会话已上传']);
  const buttons = treeNodes(tree, 'button'), option = buttons.find(x => x.props['aria-selected']);
  option.props.onPointerDown({ preventDefault() { prevented = true; } }); option.props.onClick();
  assert.equal(prevented, true); assert.equal(selected.uploadedId, 'up'); assert.equal(added, 0);
  const empty = FileMentionPopup({ id: 'menu', items: [], selected: 0, choose() {}, canUpload: false, onAdd() {} });
  assert.match(JSON.stringify(empty), /先添加参考卷附件/); assert.equal(treeNodes(empty, 'button')[0].props.disabled, true);
});
