import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

const book = (id, title, dims = {}) => ({ id, title, isVisible: true, dims: {
  zxxxk: { name: '语文' }, zxxnj: { name: '高二' }, zxxcc: { name: '选择性必修 上册' },
  zxxbb: { name: '统编版' }, ...dims } });
const books = [book('a', '统编版语文高二选择性必修上册'), book('b', '统编版语文高二选择性必修中册', { zxxcc: { name: '选择性必修 中册' } })];

function harness(fetch) {
  let slots = [], cursor = 0, effects = [];
  const react = {
    useState(init) { const i = cursor++; if (!(i in slots)) slots[i] = typeof init === 'function' ? init() : init;
      return [slots[i], next => { slots[i] = typeof next === 'function' ? next(slots[i]) : next; }]; },
    useRef(init) { const i = cursor++; return slots[i] ||= { current: init }; },
    useEffect(fn) { effects.push(fn); },
  };
  const { useTextbookSelection } = loadMentionModule('useTextbookSelection', { react, '../../lib/api': { api: { getCurriculumMaterials: fetch } } });
  const current = {};
  const render = () => { cursor = 0; const view = useTextbookSelection((key, value) => { current[key] = value; });
    effects.splice(0).forEach(fn => fn()); return view; };
  const settle = async () => { render(); await Promise.resolve(); await Promise.resolve(); return render(); };
  return { render, settle, current };
}

test('the catalogue loads without guessing subject, grade or term, and search narrows it', async () => {
  const calls = [];
  const h = harness(async params => { calls.push(params); return { items: books }; });
  await h.settle();
  assert.equal(calls[0].subject, undefined); assert.equal(calls[0].grade, undefined);
  assert.equal(calls[0].term, undefined); assert.equal(calls[0].mode, 'visible');
  assert.equal(h.render().items.length, 2); assert.equal(h.current.subject_label, undefined);
  const view = h.render(); view.setQuery('中册'); assert.equal(h.render().query, '中册');
  await h.render().lookup('中册');
  assert.equal(calls.at(-1).q, '中册');
});

test('choosing a textbook fills subject, grade, term and title explicitly', async () => {
  const h = harness(async () => ({ items: books }));
  await h.settle();
  h.render().choose(books[1]);
  assert.deepEqual([h.current.subject_label, h.current.grade_label, h.current.module, h.current.textbook],
    ['语文', '高二', '选择性必修 中册', '统编版语文高二选择性必修中册']);
});

test('the requirement form has no subject/grade/term inputs and submits the chosen textbook', () => {
  let sent = [];
  const chosen = books[0];
  const { ConversationGuidanceCard } = loadMentionModule('ConversationGuidanceCard', {
    './RequirementsReview': {RequirementsReview:'Review'},
    react: { useState: init => [typeof init === 'function' ? init() : init, () => {}], useEffect() {}, useRef: init => ({current:init}) },
    './GuidanceFields': { GuidanceFields: 'GuidanceFields' },
    './InlineTextbookSelector': { InlineTextbookSelector: 'Selector' },
    './useTextbookSelection': { useTextbookSelection: () => ({ chosen, items: books, loading: false, error: '',
      query: '', setQuery() {}, lookup() {}, choose() {} }) },
  });
  const guidance = { stage: 'ready_for_input', blocking_reasons: [], source_completeness: { complete: true, pages: 39 },
    known_values: { region_label: '广东省深圳市', purpose: 'formal', subject_label: '语文', grade_label: '高二',
      module: '选择性必修 上册', textbook: '旧教材', taught_scope: { topics: ['第一单元'], scope_confirmed: true },
      total_score_x100: 15000, duration_minutes: 150 },
    template_summary: { title: '语文卷' } };
  const tree = ConversationGuidanceCard({ guidance, onSubmit: () => {}, onInterpret: (...args) => sent.push(args), onConfirmInterpretation: () => {} });
  assert.ok(!treeNodes(tree, 'select').some(node => ['学科', '年级', '册次'].includes(node.props['aria-label'])));
  const button = treeNodes(tree, 'button').find(x => x.props.children === '理解并整理要求（调用AI）');
  assert.equal(button.props.disabled, false);
  button.props.onClick();
  assert.equal(sent[0][0].subject_label, '语文');
  assert.equal(sent[0][0].module, '选择性必修 上册');
  assert.equal(sent[0][0].material_id, 'a');
});

test('a complete source is acknowledged by the system without a checkbox', () => {
  const chosen = books[0];
  const { ConversationGuidanceCard } = loadMentionModule('ConversationGuidanceCard', {
    './RequirementsReview': {RequirementsReview:'Review'},
    react: { useState: init => [typeof init === 'function' ? init() : init, () => {}], useEffect() {}, useRef: init => ({current:init}) },
    './GuidanceFields': { GuidanceFields: 'GuidanceFields' }, './InlineTextbookSelector': { InlineTextbookSelector: 'Selector' },
    './useTextbookSelection': { useTextbookSelection: () => ({ chosen, items: books, loading: false, error: '',
      query: '', setQuery() {}, lookup() {}, choose() {} }) },
  });
  const guidance = { stage: 'ready_for_input', blocking_reasons: [], source_completeness: { complete: true, pages: 39 },
    known_values: { region_label: '广东省深圳市', purpose: 'formal', taught_scope: { topics: ['第一单元'], scope_confirmed: true },
      total_score_x100: 15000, duration_minutes: 150 }, template_summary: { title: '语文卷' } };
  let sent = [];
  const tree = ConversationGuidanceCard({ guidance, onSubmit: () => {}, onInterpret: (...args) => sent.push(args), onConfirmInterpretation: () => {} });
  assert.ok(!treeNodes(tree, 'input').some(node => node.props.type === 'checkbox'));
  assert.match(JSON.stringify(tree), /系统已核对：参考卷 /);
  treeNodes(tree, 'button').find(x => x.props.children === '理解并整理要求（调用AI）').props.onClick();
  assert.equal(sent[0][0].taught_scope.scope_confirmed, false); // Interpretation is never implicit teacher confirmation.
});
