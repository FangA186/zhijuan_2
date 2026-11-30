import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, miniDOM } from './frontend_file_mentions_harness.mjs';
const opts = loadMentionModule('fileMentionOptions');
function harness(props, root) {
  const hooks = [], effects = []; let cursor = 0;
  const React = {
    useRef(value) { const slot = cursor++; return hooks[slot] ||= { current: value }; },
    useState(value) { const slot = cursor++; if (!(slot in hooks)) hooks[slot] = value;
      return [hooks[slot], next => { hooks[slot] = typeof next === 'function' ? next(hooks[slot]) : next; }]; },
    useEffect(callback, deps) { const slot = cursor++;
      if (!hooks[slot] || deps.some((value, index) => value !== hooks[slot][index])) { hooks[slot] = deps; effects.push(callback); } },
  };
  const { useFileMentions } = loadMentionModule('useFileMentions', { react: React });
  const render = () => { cursor = 0; const state = useFileMentions(props); state.root.current = root; return state; };
  const flush = () => { const result = render(); effects.splice(0).forEach(effect => effect()); return result; };
  return { render, flush, props };
}
function keyboard(key, extras = {}) {
  return { key, keyCode: 0, nativeEvent: {}, prevented: false, stopped: false,
    preventDefault() { this.prevented = true; }, stopPropagation() { this.stopped = true; }, ...extras };
}
function setup(env, text = '请参考 @') {
  const root = env.element('div'), node = env.text(text); root.append(node); env.caret(node, text.length);
  const a = { name: 'reference.pdf', type: 'application/pdf' }, b = { name: 'image.png', type: 'image/png' };
  const key = opts.pendingFileKeys(); const props = { text, files: [a, b],
    options: opts.mentionOptions('s', 'e', [a, b], [], key), disabled: false,
    onChange(value) { props.text = value; } };
  return { root, node, props, h: harness(props, root), key };
}

test('typed @ opens searchable menu; keyboard Arrow/Enter inserts an actual atomic icon chip without sending', () => {
  const env = miniDOM();
  try {
    const { root, h } = setup(env); h.flush(); h.render().onInput();
    let state = h.render(); assert.equal(state.trigger.query, ''); assert.equal(state.visible.length, 2);
    const down = keyboard('ArrowDown'); state.onKeyDown(down); assert.equal(down.prevented, true);
    state = h.render(); assert.equal(state.selected, 1);
    const enter = keyboard('Enter'); state.onKeyDown(enter); assert.equal(enter.prevented, true);
    state = h.render(); assert.equal(state.trigger, null);
    assert.equal(root.querySelectorAll('[data-file-mention]').length, 1);
    assert.equal(root.querySelectorAll('svg').length, 1);
    assert.deepEqual(state.draft(), { text: '请参考 @image.png ', refs: { referenced_upload_indexes: [1] } });
  } finally { env.restore(); }
});
test('escape closes, IME Enter never chooses/submits, composition text survives and paste accepts plain text only', () => {
  const env = miniDOM();
  try {
    const { root, node, h } = setup(env); h.flush(); h.render().onInput();
    const escape = keyboard('Escape'); h.render().onKeyDown(escape); assert.equal(h.render().trigger, null);
    h.render().onInput(); h.render().onCompositionStart();
    const enter = keyboard('Enter', { nativeEvent: { isComposing: true } }); h.render().onKeyDown(enter);
    assert.equal(enter.prevented, false); assert.equal(root.querySelectorAll('[data-file-mention]').length, 0);
    node.nodeValue += '中文'; env.caret(node, node.nodeValue.length);
    h.render().onCompositionEnd(); assert.equal(h.props.text, node.nodeValue);
    let requested;
    h.render().onPaste({ preventDefault() {}, clipboardData: { getData(type) { requested = type; return '<img onerror=bad>'; } } });
    assert.equal(requested, 'text/plain'); assert.equal(root.querySelectorAll('img').length, 0);
    assert.match(h.render().draft().text, /<img onerror=bad>/);
    assert.deepEqual(h.render().draft().refs, {});
  } finally { env.restore(); }
});
test('controlled same text and unknown-POST busy/unbusy never rebuild editor or lose chip references', () => {
  const env = miniDOM();
  try {
    const { root, h } = setup(env); h.flush(); h.render().onInput(); h.render().onKeyDown(keyboard('Enter'));
    const chip = root.querySelectorAll('[data-file-mention]')[0], before = h.render().draft();
    h.props.disabled = true; h.flush(); assert.equal(chip.querySelectorAll('button')[0].disabled, true);
    h.props.disabled = false; h.flush();
    assert.equal(root.querySelectorAll('[data-file-mention]')[0], chip);
    assert.deepEqual(h.render().draft(), before);
    h.props.text = ''; h.flush(); assert.equal(root.textContent, '');
    assert.deepEqual(h.render().draft().refs, {});
  } finally { env.restore(); }
});
test('removing pending attachment prunes its chip and corresponding text without stale references or caret reset', () => {
  const env = miniDOM();
  try {
    const { root, h, key } = setup(env); h.flush(); h.render().onInput(); h.render().onKeyDown(keyboard('Enter'));
    h.props.files = h.props.files.slice(1);
    h.props.options = opts.mentionOptions('s', 'e', h.props.files, [], key); h.flush();
    assert.equal(root.querySelectorAll('[data-file-mention]').length, 0);
    assert.equal(h.props.text.includes('@reference.pdf'), false);
    assert.deepEqual(h.render().draft().refs, {});
  } finally { env.restore(); }
});

test('@ button opens at the existing caret and reuses a live @ query without duplicating it', () => {
  const env = miniDOM();
  try {
    const { root, node, h } = setup(env, '前文 后文'); env.caret(node, 3); h.flush();
    h.render().openMenu(); let state = h.render(); assert.equal(state.trigger.query, '');
    const before = state.draft().text; state.openMenu(); assert.equal(h.render().draft().text, before);
    h.render().onKeyDown(keyboard('Enter'));
    assert.equal(h.render().draft().text, '前文 @reference.pdf 后文');
    assert.equal(root.querySelectorAll('[data-file-mention]').length, 1);
  } finally { env.restore(); }
});
test('menu focus clamps after options disappear and stale selection never resurrects a removed file', () => {
  const env = miniDOM();
  try {
    const { root, h, key } = setup(env); h.flush(); h.render().onInput();
    h.render().onKeyDown(keyboard('ArrowDown')); const stale = h.render().visible[0];
    h.props.files = h.props.files.slice(1); h.props.options = opts.mentionOptions('s', 'e', h.props.files, [], key);
    h.flush(); assert.equal(h.render().selected, 0);
    h.render().choose(stale); assert.equal(root.querySelectorAll('[data-file-mention]').length, 0);
    assert.deepEqual(h.render().draft().refs, {});
  } finally { env.restore(); }
});

test('explicit @ button safely separates an English word and always opens without rewriting it', () => {
  const env = miniDOM();
  try {
    const { h } = setup(env, 'reference'); h.flush(); h.render().openMenu();
    assert.equal(h.render().trigger?.query, '');
    assert.equal(h.render().draft().text, 'reference @');
    h.render().onKeyDown(keyboard('Enter'));
    assert.deepEqual(h.render().draft(), { text: 'reference @reference.pdf ', refs: { referenced_upload_indexes: [0] } });
  } finally { env.restore(); }
});
