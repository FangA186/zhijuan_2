import assert from 'node:assert/strict';
import test from 'node:test';
import { loadMentionModule, treeNodes } from './frontend_file_mentions_harness.mjs';

const { guidanceFacts } = loadMentionModule('guidanceFacts');
const { DifficultyField } = loadMentionModule('DifficultyField', {
  react: { useId: () => 'difficulty-status' },
  '../../components/WorkbenchSelect': { WorkbenchSelect: 'WorkbenchSelect' },
});
const { difficultyDistribution, validateDifficultyFields } = loadMentionModule('difficultyLevels');

test('presets, custom percent input, and ratio roundtrip', () => {
  let values = guidanceFacts(null, null, { difficulty_level: 'easy' });
  const render = () => DifficultyField({
    values,
    update: (key, value) => { values = { ...values, [key]: value }; },
  });
  const choose = value => treeNodes(render(), 'WorkbenchSelect')[0].props.onChange(value);
  const enter = (index, value) => treeNodes(render(), 'input')[index].props.onChange({ target: { value } });
  const feedback = () => treeNodes(render(), 'p')[0].props.children;

  assert.deepEqual(difficultyDistribution(values), { basic: 70, medium: 25, advanced: 5 });
  choose('competition');
  assert.deepEqual(difficultyDistribution(values), { basic: 10, medium: 30, advanced: 60 });
  choose('custom');
  assert.deepEqual(treeNodes(render(), 'input').map(node => node.props.value), ['10', '30', '60']);

  enter(0, '0');
  assert.match(feedback(), /还差 10%/);
  assert.equal(validateDifficultyFields(values).valid, false);
  enter(1, '41');
  assert.match(feedback(), /超出 1%/);
  enter(1, '40.5');
  assert.match(feedback(), /整数/);
  enter(1, '40');
  assert.equal(validateDifficultyFields(values).valid, true);

  const saved = { difficulty_level: values.difficulty_level, difficulty_distribution: difficultyDistribution(values) };
  assert.deepEqual(saved.difficulty_distribution, { basic: 0, medium: 40, advanced: 60 });
  values = guidanceFacts(null, null, saved);
  assert.deepEqual(treeNodes(render(), 'input').map(node => node.props.value), ['0', '40', '60']);
});

test('new material needs a choice and older stored difficulty remains editable', () => {
  assert.equal(guidanceFacts(null, { values: {} }).difficulty_level, '');
  const legacy = guidanceFacts(null, null, undefined, { difficulty_level: 'hard' });
  assert.equal(legacy.difficulty_level, 'hard');
  assert.deepEqual(difficultyDistribution(legacy), { basic: 30, medium: 40, advanced: 30 });
  assert.equal(guidanceFacts(null, null, undefined, {}).difficulty_level, 'medium');
});

test('exam settings block invalid custom percentages and send a valid numeric ratio', async () => {
  const { DraftGuidanceCard } = loadMentionModule('DraftGuidanceCard', {
    react: { useState: init => [typeof init === 'function' ? init() : init, () => {}],
      useRef: current => ({ current }), useEffect() {} },
    './ExamSettingsView': { ExamSettingsView: 'ExamSettingsView' },
    './GuidanceFields': { GuidanceFields: 'GuidanceFields' },
    './DraftRequirementsBrief': { DraftRequirementsBrief: 'DraftRequirementsBrief' },
    './PaperSetupOptions': { PaperSetupOptions: 'PaperSetupOptions' },
    './usePaperSetup': { usePaperSetup: () => ({ values: {}, blocked: [], delivery: { mode: 'separate' } }) },
    './DurationChoices': { DurationChoices: 'DurationChoices' },
    './SelectedScopeTree': { SelectedScopeTree: 'SelectedScopeTree' },
    './BatchManifestSection': { BatchManifestSection: 'BatchManifestSection' },
    './PaperListContext': { usePaperListContext: () => null },
    '../../components/WorkbenchSelect': { WorkbenchSelect: 'WorkbenchSelect' },
  });
  const snapshot = {
    session_id: 'difficulty-test', structure: { unresolved: [] },
    curriculum_selection: { selection_hash: 'scope-hash', textbooks: [{ material_id: 'book' }] },
  };
  const sent = [];
  const render = medium => DraftGuidanceCard({
    snapshot, settingsOnly: true, onGenerated() {}, onEditTextbook() {},
    draft: { enabled: true, paper: { setup: { values: {
      title: '示例卷', region: '北京市', duration_minutes: 60, purpose: 'formal',
      difficulty_level: 'custom', difficulty_distribution: { basic: 0, medium, advanced: 60 },
    } } }, saveSetup: async values => { sent.push(values); return false; } },
  }).props;

  const invalid = render(30);
  assert.deepEqual(invalid.blocked, ['有效难度比例']);
  await invalid.onSave();
  assert.equal(sent.length, 0);
  const valid = render(40);
  assert.deepEqual(valid.blocked, []);
  await valid.onSave();
  assert.equal(sent[0].difficulty_level, 'custom');
  assert.deepEqual(sent[0].difficulty_distribution, { basic: 0, medium: 40, advanced: 60 });
});
