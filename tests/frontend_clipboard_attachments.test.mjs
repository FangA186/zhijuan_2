import assert from 'node:assert/strict';
import test from 'node:test';
import { File } from 'node:buffer';
import { loadMentionModule, miniDOM } from './frontend_file_mentions_harness.mjs';

function editor(config = {}) {
  const env = miniDOM(), root = env.element('div'), node = env.text('原有要求');
  root.append(node); env.caret(node, node.nodeValue.length);
  const hooks = []; let cursor = 0;
  const React = {
    useRef: value => hooks[cursor++] ||= { current: value },
    useState(value) { const index = cursor++; if (!(index in hooks)) hooks[index] = value;
      return [hooks[index], next => { hooks[index] = typeof next === 'function' ? next(hooks[index]) : next; }]; },
    useEffect() { cursor++; },
  };
  const added = [], props = { text: '原有要求', files: [], options: [], disabled: false, canUpload: true,
    onChange: text => { props.text = text; }, onFiles: files => added.push(...files), ...config };
  const { useFileMentions } = loadMentionModule('useFileMentions', { react: React });
  const render = () => { cursor = 0; const state = useFileMentions(props); state.root.current = root; return state; };
  const paste = (files = [], extra = {}) => {
    let prevented = false;
    render().onPaste({ preventDefault() { prevented = true; }, clipboardData: {
      files, items: [], types: files.length ? ['Files'] : ['text/plain'], getData: () => '', ...extra,
    } });
    return { prevented, state: render() };
  };
  return { env, render, paste, added, props };
}
const doc = () => new File(['test'], '命题要求.docx', { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });

test('native copied files append as pending attachments, ignoring companion filename text and preserving draft', () => {
  const h = editor();
  try {
    const file = doc(), { prevented } = h.paste([file], { getData: () => file.name });
    assert.equal(prevented, true); assert.deepEqual(h.added, [file]);
    assert.equal(h.render().draft().text, '原有要求'); assert.deepEqual(h.render().draft().refs, {});
  } finally { h.env.restore(); }
});
test('file items fallback works and a mirrored files/items list adds each payload only once', () => {
  const h = editor();
  try {
    const file = doc(), items = [{ kind: 'file', getAsFile: () => file }];
    h.paste([], { items, types: ['Files'] }); assert.deepEqual(h.added, [file]);
    h.paste([file], { items }); assert.equal(h.added.length, 2);
  } finally { h.env.restore(); }
});
test('nameless PNG screenshot becomes a supported image attachment', () => {
  const h = editor();
  try {
    h.paste([new File(['png'], '', { type: 'image/png' })]);
    assert.match(h.added[0].name, /\.png$/); assert.equal(h.added[0].type, 'image/png');
  } finally { h.env.restore(); }
});
test('upload permission, busy editor and composition prevent adding files without corrupting text', () => {
  for (const config of [{ canUpload: false }, { disabled: true }, { composing: true }]) {
    const h = editor(config);
    try {
      if (config.composing) h.render().onCompositionStart();
      h.paste([doc()]); assert.deepEqual(h.added, []); assert.equal(h.render().draft().text, '原有要求');
    } finally { h.env.restore(); }
  }
});
test('unsupported or over-limit batches fail atomically while current attachments survive', () => {
  const cases = [
    { incoming: [new File(['x'], '程序.exe')], config: {}, error: /PDF|DOCX/ },
    { incoming: [new File(['x'], '伪装.exe', { type: 'image/png' })], config: {}, error: /PDF|DOCX/ },
    { incoming: [new File([], '空文件.docx')], config: {}, error: /为空|下载/ },
    { incoming: [new File([new Uint8Array(50 * 1024 * 1024 + 1)], '大文件.pdf')], config: {}, error: /50/ },
    { incoming: [doc()], config: { files: Array.from({ length: 10 }, doc) }, error: /10/ },
  ];
  for (const item of cases) {
    const h = editor(item.config);
    try {
      h.paste(item.incoming); assert.deepEqual(h.added, []); assert.match(h.render().error, item.error);
    } finally { h.env.restore(); }
  }
});
test('unreadable copied file gives actionable feedback instead of a false upload or filename insertion', () => {
  const h = editor();
  try {
    h.paste([], { types: ['Files'], items: [{ kind: 'file', getAsFile: () => null }] });
    assert.deepEqual(h.added, []); assert.match(h.render().error, /剪贴板|下载/);
    assert.equal(h.render().draft().text, '原有要求');
  } finally { h.env.restore(); }
});
test('ordinary clipboard text stays plain, including text that looks like markup', () => {
  const h = editor();
  try {
    h.paste([], { getData: type => type === 'text/plain' ? '<img onerror=bad>' : '' });
    assert.equal(h.render().draft().text, '原有要求<img onerror=bad>'); assert.deepEqual(h.added, []);
  } finally { h.env.restore(); }
});

 test('a file exactly 50 MiB can be pasted without losing draft text', () => {
  const h = editor();
  try {
    const file = new File([new Uint8Array(50 * 1024 * 1024)], '边界文件.pdf');
    h.paste([file]); assert.deepEqual(h.added, [file]);
    assert.equal(h.render().draft().text, '原有要求');
  } finally { h.env.restore(); }
});
