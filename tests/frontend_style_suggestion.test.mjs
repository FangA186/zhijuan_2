import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

const items = [
  {style: 'layered', label: '分层递进设问', percent: 40},
  {style: 'direct', label: '简洁直接设问', percent: 30},
  {style: 'scenario', label: '生活情景应用', percent: 20},
  {style: 'material', label: '材料分析整合', percent: 10},
];

test('style panel renders pie percentages, editable rows and add/remove commits', () => {
  const { StyleSuggestionPanel } = loadMentionModule('StyleSuggestionPanel',
    { 'lucide-react': { Plus: 'PlusIcon', Trash2: 'TrashIcon' } });
  let next = { mode: 'exclusive', items };
  const render = () => StyleSuggestionPanel({ styles: { mode: 'exclusive', items: next.items },
    total: next.items.reduce((sum, item) => sum + item.percent, 0), invalid: false, disabled: false,
    onChange: value => { next = value; } });
  const tree = render();
  const pie = treeNodes(tree, 'div').find(node => node.props.className === 'six-style-pie');
  assert.ok(pie, 'pie chart missing');
  assert.match(pie.props.style.background, /conic-gradient/);
  for (const percent of [40, 30, 20, 10]) {
    assert.ok(JSON.stringify(tree).includes(String(percent)), 'percentage ' + percent);
  }
  const nameInput = treeNodes(tree, 'input').find(node => node.props['aria-label'] === '风格1名称');
  assert.equal(nameInput.props.value, '分层递进设问');
  nameInput.props.onChange({ target: { value: '新名称' } });
  assert.equal(next.items[0].label, '新名称');
  const remove = treeNodes(tree, 'button').find(node => node.props['aria-label'] === '移除风格2');
  remove.props.onClick();
  assert.equal(next.items.length, 3);
  const refreshed = render();
  const add = treeNodes(refreshed, 'button').find(node => node.props['aria-label'] === '添加风格');
  add.props.onClick();
  assert.equal(next.items.length, 4);
  assert.ok(treeNodes(tree, 'p').some(node => JSON.stringify(node.props.children).includes('合计')));
});

test('generation stage follows the mock: inline styles, requirements, adopt and no verbose copy', () => {
  const source = readFileSync(new URL('../apps/web/src/pages/conversation/AIGenerationStage.tsx', import.meta.url), 'utf8');
  assert.match(source, /StyleSuggestionPanel/);
  assert.match(source, /具体要求/);
  assert.match(source, /采用建议/);
  assert.match(source, /不限风格/);
  assert.match(source, /让 AI 给建议/);
  assert.doesNotMatch(source, /比例按独立小题数换算|查看与调整建议|建议采用后才用于出题/);
});

test('adopt, unrestricted and refine actions keep their explicit payloads', async () => {
  const { AIGenerationStage } = loadMentionModule('AIGenerationStage', {
    react: { useState: initial => [typeof initial === 'function' ? initial() : initial, () => {}],
      useEffect() {} },
    'lucide-react': { Plus: 'PlusIcon', Trash2: 'TrashIcon' },
    './DraftTaskStatus': { DraftTaskStatus: 'TaskStatus' },
    '../../vendor/react-bits/SpotlightCard': { default: 'Card' },
    '../../types/draftSetup': {},
  });
  const adviceStyles = { mode: 'exclusive', items: items };
  const setup = { setup_id: 's1', values: { title: '卷', content_requirements: null, duration_minutes: 120,
      difficulty_level: 'hard', paper_delivery: { mode: 'separate' } },
    style_decision: 'pending', accepted_styles: { mode: 'exclusive', items: [] }, stale: false,
    guidance: undefined, advice: { job_id: 'a1', status: 'COMPLETED', prompt: 'p',
      suggestion: { summary: '由概念辨认到综合运用。', styles: adviceStyles } } };
  const calls = [];
  const draft = { readOnly: false, busy: false, error: null, paper: { setup },
    chooseStyles: async (...args) => { calls.push(['choose', ...args]); return true; },
    adviseStyles: async (...args) => { calls.push(['advise', ...args]); return true; },
    startPrepared: async () => true };
  const snapshot = { session_id: 'sid', execution_runtime: { ready: true }, task: {},
    curriculum_selection: { textbooks: [{ title: '人教版' }] } };
  const tree = AIGenerationStage({ draft, snapshot, onBack: () => {} });
  const buttons = treeNodes(tree, 'button');
  const adopt = buttons.find(node => node.props.children === '采用建议');
  assert.ok(adopt, 'adopt button');
  await adopt.props.onClick();
  assert.deepEqual(calls.at(-1), ['choose', 's1', 'a1', adviceStyles]);
  const unrestricted = buttons.find(node => node.props.children === '不限风格');
  await unrestricted.props.onClick();
  assert.deepEqual(calls.at(-1), ['choose', 's1', null, null, true]);
  const send = buttons.find(node => node.props.children === '发送');
  await send.props.onClick();
  const advise = calls.at(-1);
  assert.equal(advise[0], 'advise');
  assert.equal(advise[2], '由概念辨认到综合运用。');
  assert.deepEqual(advise[3], adviceStyles);
});
