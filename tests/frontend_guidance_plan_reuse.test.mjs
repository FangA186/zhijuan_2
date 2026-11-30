import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import ts from '../apps/web/node_modules/typescript/lib/typescript.js';
function load(path, deps = {}) {
  const source = readFileSync(new URL('../apps/web/src/pages/conversation/' + path, import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS,
    target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX } }).outputText;
  const exports = {};
  new Function('require', 'exports', code)(name => deps[name] || {
    jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }) }, exports);
  return exports;
}
const facts = load('guidanceFacts.ts', { './difficultyLevels': load('difficultyLevels.ts') });
const rules = load('guidancePlanReuse.ts', { './guidanceFacts': facts });
const guidance = { stage: 'ready_for_input', known_values: { title: '原要求', subject_label: '化学',
  grade_label: '九年级', textbook: '已确认教材', material_id: 'book', module: '上册', region: '江西省上饶市',
  taught_scope: { topics: ['第一单元', '第二单元'] }, duration_minutes: 60, total_score_x100: 10000,
  purpose: 'practice' }, template_summary: { title: '原标题' }, blocking_reasons: [] };
function render({ editing = false, values = facts.guidanceFacts(guidance), reuse = true } = {}) {
  const calls = []; const submissions = [];
  let index = 0;
  const component = load('ConversationGuidanceCard.tsx', {
    react: { useRef: current => ({ current }), useState: init => { const slot = index++; calls.push('state');
      return [slot === 0 ? values : slot === 3 ? editing : typeof init === 'function' ? init() : init,
        value => calls.push(['set', slot, value])]; }, useEffect: () => calls.push('effect') },
    './requirementsForm': load('requirementsForm.ts'), './RequirementsReview': { RequirementsReview: 'REVIEW' },
    './guidanceFacts': facts, './guidancePlanReuse': rules,
    './guidanceLabels': { blockerLabel: x => x, toLabel: x => x, translateReason: x => x },
    './useTextbookSelection': { useTextbookSelection: () => { calls.push('textbook');
      return { chosen: { id: 'book' }, loading: false }; } },
    './GuidanceFields': { GuidanceFields: 'FIELDS' }, './InlineTextbookSelector': { InlineTextbookSelector: 'BOOKS' },
  });
  const tree = component.ConversationGuidanceCard({ guidance, reusePlanReady: reuse,
    onSubmit: () => {}, onInterpret: (...args) => submissions.push(args), onConfirmInterpretation: () => {} });
  return { tree, calls, submissions };
}
function nodes(tree, type) {
  if (tree == null || typeof tree !== 'object') return [];
  if (Array.isArray(tree)) return tree.flatMap(n => nodes(n, type));
  return (tree.type === type ? [tree] : []).concat(nodes(tree.props?.children, type));
}
const text = tree => JSON.stringify(tree);
test('ready unchanged plan is read-only and cannot invoke old confirmation submit', () => {
  const value = render();
  assert.match(text(value.tree), /复用原蓝图/);
  assert.doesNotMatch(text(value.tree), /理解并整理要求/);
  assert.equal(nodes(value.tree, 'FIELDS').length, 0);
  nodes(value.tree, 'button')[0].props.onClick();
  assert.equal(value.submissions.length, 0);
  assert.equal(value.calls.find(x => Array.isArray(x) && x[1] === 3)[2], true);
});
test('explicit editing with unchanged or reverted fields still cannot submit planning', () => {
  const value = render({ editing: true });
  const submit = nodes(value.tree, 'button').find(b => text(b).includes('理解并整理要求'));
  assert.equal(submit.props.disabled, true);
  submit.props.onClick();
  assert.equal(value.submissions.length, 0);
  assert.match(text(value.tree), /要求没有实际变更/);
});
test('real edited field needs explicit save with new planning fee disclosure', () => {
  const value = render({ editing: true, values: { ...facts.guidanceFacts(guidance), title: '新要求' } });
  const submit = nodes(value.tree, 'button').find(b => text(b).includes('理解并整理要求'));
  assert.equal(submit.props.disabled, false);
  submit.props.onClick();
  assert.equal(value.submissions.length, 1);
  assert.equal(value.submissions[0][0].title, '新要求');
  assert.match(text(value.tree), /新的模型费用/);
});
test('all hooks precede read-only versus edit branch and HMR reset is explicit', () => {
  const readonly = render(), editable = render({ editing: true });
  assert.deepEqual(readonly.calls.filter(x => typeof x === 'string'), editable.calls.filter(x => typeof x === 'string'));
  assert.match(readFileSync(new URL('../apps/web/src/pages/conversation/ConversationGuidanceCard.tsx', import.meta.url), 'utf8'), /^\/\/ @refresh reset/);
});
test('format-only numeric scope or whitespace changes do not cause replanning', () => {
  const same = { ...facts.guidanceFacts(guidance), duration_minutes: '060', total_score: '100.00',
    scope: '第一单元，第二单元', region: '江西省 上饶市', title: ' 原要求 ' };
  assert.equal(rules.guidanceRequirementsChanged(same, guidance, 'book'), false);
  assert.equal(rules.guidanceRequirementsChanged(same, guidance, 'different-book'), true);
});
test('legacy no reusable plan requires AI interpretation before confirmation', () => {
  const value = render({ reuse: false });
  assert.match(text(value.tree), /理解并整理要求/);
  assert.equal(nodes(value.tree, 'FIELDS').length, 1);
});
